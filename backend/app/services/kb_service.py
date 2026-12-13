from __future__ import annotations

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import KbDocument, KbRevision, User, utcnow
from app.security import GooglyError

logger = logging.getLogger("googly.kb_service")

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-_/.:]*", re.IGNORECASE)
_SLUG_INVALID_RE = re.compile(r"[^a-z0-9]+")

EVIDENCE_PRIORITY_BONUS: dict[str, float] = {
    "published": 0.15,
    "organizer_provided": 0.08,
    "draft": 0.0,
}

SEMANTIC_MIN_SIMILARITY = 0.48
RRF_K = 30.0
LAZY_EMBED_MAX_DOCS = 15


def slugify(text: str, max_length: int = 120) -> str:
    base = _SLUG_INVALID_RE.sub("-", (text or "").lower().strip()).strip("-")
    return (base or "document")[:max_length].rstrip("-")


def tokenize(text: str) -> list[str]:
    if not text:
        return []
    raw_tokens = _TOKEN_RE.findall(text.lower())
    expanded: list[str] = []
    for tok in raw_tokens:
        expanded.append(tok)
        if "-" in tok or "_" in tok or "/" in tok:
            for part in re.split(r"[-_/.:]+", tok):
                if len(part) >= 2 and part != tok:
                    expanded.append(part)
    return expanded


def extract_excerpt(content_md: str, query_tokens: list[str], max_chars: int = 320) -> str:
    text = re.sub(r"\s+", " ", (content_md or "").strip())
    if len(text) <= max_chars:
        return text
    lower = text.lower()
    best_pos = -1
    for tok in query_tokens:
        pos = lower.find(tok)
        if pos != -1 and (best_pos == -1 or pos < best_pos):
            best_pos = pos
    if best_pos == -1:
        return text[:max_chars].rstrip() + "..."
    start = max(0, best_pos - 80)
    end = min(len(text), start + max_chars)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet


@dataclass
class KbSearchHit:
    document: KbDocument
    score: float
    excerpt: str
    search_mode: str = "lexical"


def rank_kb_documents(
    docs: list[KbDocument],
    query: str,
    *,
    limit: int | None = None,
    query_embedding: list[float] | None = None,
    embedding_model: str | None = None,
) -> list[KbSearchHit]:
    """Rank KB documents with BM25 + field boosts + optional Gemini embedding RRF + evidence priority."""
    q_clean = (query or "").strip()
    if not q_clean:
        ordered = sorted(
            docs,
            key=lambda d: (
                -EVIDENCE_PRIORITY_BONUS.get(d.evidence_tag, 0.0),
                -(d.updated_at.timestamp() if d.updated_at else 0.0),
            ),
        )
        hits = [
            KbSearchHit(
                document=d,
                score=round(1.0 + EVIDENCE_PRIORITY_BONUS.get(d.evidence_tag, 0.0), 4),
                excerpt=extract_excerpt(d.content_md, []),
                search_mode="lexical",
            )
            for d in ordered
        ]
        return hits[:limit] if limit is not None else hits

    q_tokens = tokenize(q_clean)
    if not q_tokens and query_embedding is None:
        return []
    q_lower = q_clean.lower()
    unique_q = list(dict.fromkeys(q_tokens))

    # Build corpus stats for BM25
    doc_body_tokens: list[list[str]] = []
    doc_freqs: Counter[str] = Counter()
    for d in docs:
        tokens = tokenize(f"{d.title} {d.slug} {' '.join(d.tags)} {d.category} {d.content_md}")
        doc_body_tokens.append(tokens)
        for t in set(tokens):
            doc_freqs[t] += 1

    n_docs = max(len(docs), 1)
    avgdl = sum(len(t) for t in doc_body_tokens) / n_docs if doc_body_tokens else 1.0
    avgdl = max(avgdl, 1.0)
    k1 = 1.5
    b = 0.75

    lexical_scores: list[float] = []
    exact_anchors: list[float] = []

    for doc, tokens in zip(docs, doc_body_tokens):
        tf = Counter(tokens)
        dl = len(tokens)
        bm25 = 0.0
        for qt in unique_q:
            freq = tf.get(qt, 0)
            if freq == 0:
                continue
            df = doc_freqs.get(qt, 0)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = freq + k1 * (1.0 - b + b * (dl / avgdl))
            bm25 += idf * ((freq * (k1 + 1.0)) / denom)

        # Field boosts (title, slug, tags, category, exact phrase)
        title_l = doc.title.lower()
        slug_l = doc.slug.lower()
        tags_l = [t.lower() for t in doc.tags]
        cat_l = doc.category.lower()
        body_l = doc.content_md.lower()

        field_boost = 0.0
        if q_lower in title_l:
            field_boost += 4.5
        if q_lower in slug_l:
            field_boost += 4.0
        if q_lower in body_l:
            field_boost += 1.8

        for qt in unique_q:
            if qt in title_l:
                field_boost += 2.2
            if qt in slug_l:
                field_boost += 2.0
            if any(qt == tg or qt in tg for tg in tags_l):
                field_boost += 2.0
            if qt in cat_l:
                field_boost += 0.8

        lexical_scores.append(bm25 + field_boost)

        anchor = 0.0
        if q_lower == title_l or q_lower == slug_l:
            anchor = 1.2
        elif q_lower in title_l or q_lower in slug_l:
            anchor = 0.8
        elif unique_q and all(qt in title_l or qt in slug_l for qt in unique_q):
            anchor = 0.45
        exact_anchors.append(anchor)

    # Pure lexical path (preserves exact existing BM25 scoring when query_embedding is absent)
    if query_embedding is None:
        hits: list[KbSearchHit] = []
        for doc, lex_score in zip(docs, lexical_scores):
            if lex_score <= 0.0:
                continue
            total_score = lex_score + EVIDENCE_PRIORITY_BONUS.get(doc.evidence_tag, 0.0)
            hits.append(
                KbSearchHit(
                    document=doc,
                    score=round(total_score, 4),
                    excerpt=extract_excerpt(doc.content_md, unique_q),
                    search_mode="lexical",
                )
            )
        hits.sort(
            key=lambda h: (
                -h.score,
                -EVIDENCE_PRIORITY_BONUS.get(h.document.evidence_tag, 0.0),
            )
        )
        return hits[:limit] if limit is not None else hits

    # Hybrid BM25 + Gemini Embeddings path
    from app.services.embeddings import cosine_similarity

    target_model = (embedding_model or settings.embedding_model or "gemini-embedding-001").strip()
    similarities: list[float | None] = []
    any_semantic_scored = False

    for doc in docs:
        sim: float | None = None
        if doc.embedding_model == target_model:
            doc_vec = doc.embedding_vector
            if doc_vec is not None and len(doc_vec) == len(query_embedding):
                sim = cosine_similarity(query_embedding, doc_vec)
                any_semantic_scored = True
        similarities.append(sim)

    # If no docs had matching embeddings, gracefully fall back to pure lexical BM25 scores
    if not any_semantic_scored:
        hits = []
        for doc, lex_score in zip(docs, lexical_scores):
            if lex_score <= 0.0:
                continue
            total_score = lex_score + EVIDENCE_PRIORITY_BONUS.get(doc.evidence_tag, 0.0)
            hits.append(
                KbSearchHit(
                    document=doc,
                    score=round(total_score, 4),
                    excerpt=extract_excerpt(doc.content_md, unique_q),
                    search_mode="lexical",
                )
            )
        hits.sort(
            key=lambda h: (
                -h.score,
                -EVIDENCE_PRIORITY_BONUS.get(h.document.evidence_tag, 0.0),
            )
        )
        return hits[:limit] if limit is not None else hits

    # Compute 1-based lexical and semantic ranks for RRF (k=30)
    lex_indices = [i for i, sc in enumerate(lexical_scores) if sc > 0.0]
    lex_indices.sort(
        key=lambda i: (
            -lexical_scores[i],
            -EVIDENCE_PRIORITY_BONUS.get(docs[i].evidence_tag, 0.0),
        )
    )
    lex_ranks: dict[int, int] = {idx: rank for rank, idx in enumerate(lex_indices, start=1)}

    sem_indices = [
        i
        for i, sim in enumerate(similarities)
        if sim is not None and sim >= SEMANTIC_MIN_SIMILARITY
    ]
    sem_indices.sort(
        key=lambda i: (
            -(similarities[i] or 0.0),
            -EVIDENCE_PRIORITY_BONUS.get(docs[i].evidence_tag, 0.0),
        )
    )
    sem_ranks: dict[int, int] = {idx: rank for rank, idx in enumerate(sem_indices, start=1)}

    hits = []
    for i, doc in enumerate(docs):
        lex_score = lexical_scores[i]
        sim = similarities[i]
        is_sem_hit = sim is not None and sim >= SEMANTIC_MIN_SIMILARITY
        if lex_score <= 0.0 and not is_sem_hit:
            continue

        rrf_lex = (RRF_K / (RRF_K + lex_ranks[i])) if i in lex_ranks else 0.0
        rrf_sem = (RRF_K / (RRF_K + sem_ranks[i])) if i in sem_ranks else 0.0
        sim_bonus = float(sim) if is_sem_hit and sim is not None else 0.0
        lex_strength = min(0.6, math.log1p(lex_score) * 0.2) if lex_score > 0.0 else 0.0
        anchor_bonus = exact_anchors[i]
        evidence_bonus = EVIDENCE_PRIORITY_BONUS.get(doc.evidence_tag, 0.0)

        blended_score = (
            rrf_lex + rrf_sem + sim_bonus + lex_strength + anchor_bonus + evidence_bonus
        )
        hits.append(
            KbSearchHit(
                document=doc,
                score=round(blended_score, 4),
                excerpt=extract_excerpt(doc.content_md, unique_q),
                search_mode="hybrid",
            )
        )

    hits.sort(
        key=lambda h: (
            -h.score,
            -EVIDENCE_PRIORITY_BONUS.get(h.document.evidence_tag, 0.0),
        )
    )
    return hits[:limit] if limit is not None else hits


async def get_kb_doc_by_id_or_slug(db: AsyncSession, id_or_slug: str) -> KbDocument | None:
    res = await db.execute(
        select(KbDocument).where(
            or_(KbDocument.id == id_or_slug, KbDocument.slug == id_or_slug)
        )
    )
    return res.scalar_one_or_none()


async def ensure_unique_slug(db: AsyncSession, desired_slug: str) -> str:
    base = slugify(desired_slug)
    candidate = base
    suffix = 2
    while True:
        res = await db.execute(select(KbDocument.id).where(KbDocument.slug == candidate))
        if res.scalar_one_or_none() is None:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


async def search_kb_documents(
    db: AsyncSession,
    *,
    q: str | None = None,
    category: str | None = None,
    evidence_tag: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    space_id: str | None = None,
    include_chapter: bool = True,
    exclude_archived_spaces: bool = False,
    include_pending: bool = True,
    limit: int | None = None,
    user: User | None = None,
    use_semantic: bool = True,
    search_meta: dict[str, Any] | None = None,
) -> tuple[list[KbSearchHit], int]:
    """Query and rank KB documents (Hybrid BM25 + Gemini Embeddings), returning hits & pending count."""
    from app.services.spaces_service import (
        build_space_column_condition,
        get_active_space_ids,
        resolve_space_filter,
    )

    stmt = select(KbDocument)
    pending_stmt = select(func.count(KbDocument.id)).where(
        or_(KbDocument.status == "pending_review", KbDocument.draft_content_md.is_not(None))
    )

    if space_id is not None:
        mode, resolved_space_id = await resolve_space_filter(db, space_id)
        space_cond = build_space_column_condition(
            KbDocument.event_space_id,
            mode,
            resolved_space_id,
            include_chapter=include_chapter,
        )
        if space_cond is not None:
            stmt = stmt.where(space_cond)
            pending_stmt = pending_stmt.where(space_cond)
    elif exclude_archived_spaces:
        active_ids = await get_active_space_ids(db)
        if active_ids:
            active_cond = or_(
                KbDocument.event_space_id.is_(None),
                KbDocument.event_space_id.in_(active_ids),
            )
        else:
            active_cond = KbDocument.event_space_id.is_(None)
        stmt = stmt.where(active_cond)
        pending_stmt = pending_stmt.where(active_cond)

    if category:
        stmt = stmt.where(KbDocument.category == category)
    if evidence_tag:
        stmt = stmt.where(KbDocument.evidence_tag == evidence_tag)

    if status == "pending_review":
        stmt = stmt.where(
            or_(KbDocument.status == "pending_review", KbDocument.draft_content_md.is_not(None))
        )
    elif status and status != "all":
        stmt = stmt.where(KbDocument.status == status)
    elif status is None:
        if include_pending:
            stmt = stmt.where(KbDocument.status != "archived")
        else:
            stmt = stmt.where(KbDocument.status == "published")

    res = await db.execute(stmt)
    docs = list(res.scalars().all())

    if tag:
        tag_l = tag.strip().lower()
        docs = [d for d in docs if any(t.lower() == tag_l for t in d.tags)]

    q_clean = (q or "").strip()
    query_embedding: list[float] | None = None
    used_model: str | None = None
    search_mode = "lexical"

    if q_clean and use_semantic and docs:
        from app.services.embeddings import embed_text, ensure_document_embedding

        q_emb_res = await embed_text(db, user, q_clean, task_type="RETRIEVAL_QUERY")
        if q_emb_res is not None:
            query_embedding, used_model = q_emb_res
            has_any_emb = any(
                d.embedding_model == used_model and bool(d.embedding_json) for d in docs
            )
            if not has_any_emb:
                lazily_indexed = 0
                for candidate in docs[:LAZY_EMBED_MAX_DOCS]:
                    try:
                        did_embed = await ensure_document_embedding(
                            db, candidate, user=user, commit=False
                        )
                        if did_embed:
                            lazily_indexed += 1
                    except Exception:
                        logger.warning(
                            "Lazy embedding failed for KB doc '%s'",
                            candidate.slug,
                            exc_info=True,
                        )
                if lazily_indexed > 0:
                    try:
                        await db.commit()
                    except Exception:
                        logger.warning("Failed to commit lazily generated KB embeddings", exc_info=True)
                        await db.rollback()
                has_any_emb = any(
                    d.embedding_model == used_model and bool(d.embedding_json) for d in docs
                )

            if has_any_emb:
                search_mode = "hybrid"

    hits = rank_kb_documents(
        docs,
        q_clean,
        limit=limit,
        query_embedding=query_embedding if search_mode == "hybrid" else None,
        embedding_model=used_model if search_mode == "hybrid" else None,
    )

    if search_meta is not None:
        search_meta["search_mode"] = search_mode
        search_meta["embedding_model"] = used_model if search_mode == "hybrid" else None

    pending_res = await db.execute(pending_stmt)
    pending_count = int(pending_res.scalar() or 0)
    return hits, pending_count


async def create_kb_document(
    db: AsyncSession,
    *,
    user: User,
    title: str,
    content_md: str,
    slug: str | None = None,
    category: str = "Event Operations",
    evidence_tag: str = "draft",
    status: str = "published",
    tags: list[str] | None = None,
    source_path: str | None = None,
    google_doc_id: str | None = None,
    event_space_id: str | None = None,
    change_note: str = "Initial version",
) -> KbDocument:
    """Create a KB doc with strict RBAC enforcement and initial v1 revision."""
    from app.services.spaces_service import resolve_event_space_id

    resolved_space_id = await resolve_event_space_id(db, event_space_id)

    if slug:
        normalized_slug = slugify(slug)
        existing = await db.execute(select(KbDocument.id).where(KbDocument.slug == normalized_slug))
        if existing.scalar_one_or_none() is not None:
            raise GooglyError(
                status_code=409,
                detail=f"KB document with slug '{normalized_slug}' already exists",
                code="DUPLICATE_SLUG",
            )
    else:
        normalized_slug = await ensure_unique_slug(db, title)

    effective_status = status
    effective_evidence = evidence_tag
    if not user.is_admin:
        effective_status = "pending_review"
        if effective_evidence == "published":
            effective_evidence = "draft"

    now = utcnow()
    doc = KbDocument(
        slug=normalized_slug,
        title=title.strip(),
        category=(category or "Event Operations").strip(),
        evidence_tag=effective_evidence,
        status=effective_status,
        content_md=content_md or "",
        source_path=source_path,
        google_doc_id=google_doc_id,
        event_space_id=resolved_space_id,
        version=1,
        created_by_id=user.id,
        updated_by_id=user.id,
        created_at=now,
        updated_at=now,
    )
    doc.tags = tags or []
    db.add(doc)
    await db.flush()

    rev = KbRevision(
        doc_id=doc.id,
        version=1,
        content_md=doc.content_md,
        change_note=change_note or "Initial version",
        edited_by_id=user.id,
        created_at=now,
    )
    db.add(rev)
    await db.commit()
    await db.refresh(doc)

    # Best-effort embedding indexing (never blocks saving a KB doc if no API key is configured)
    try:
        from app.services.embeddings import ensure_document_embedding

        await ensure_document_embedding(db, doc, user=user, commit=True)
    except Exception:
        logger.warning(
            "Best-effort embedding generation failed for created KB doc '%s'",
            doc.slug,
            exc_info=True,
        )

    return doc


async def update_kb_document(
    db: AsyncSession,
    *,
    doc: KbDocument,
    user: User,
    title: str | None = None,
    category: str | None = None,
    evidence_tag: str | None = None,
    status: str | None = None,
    content_md: str | None = None,
    tags: list[str] | None = None,
    source_path: str | None = None,
    event_space_id: str | None = None,
    update_space: bool = False,
    change_note: str = "Updated document",
    direct: bool = False,
) -> KbDocument:
    """Update a KB doc.

    Published docs are never changed in place by people or agents: title/content
    edits are stored as a draft and the published text keeps being used for
    retrieval until an admin publishes. ``direct=True`` (Google syncs) bypasses this.
    """
    route_to_draft = (not direct) and doc.status == "published" and (
        title is not None or content_md is not None
    )
    if route_to_draft:
        if title is not None:
            t = title.strip()
            doc.draft_title = t if t != doc.title else None
        if content_md is not None:
            doc.draft_content_md = content_md if content_md != doc.content_md else None
        if tags is not None:
            doc.tags = tags
        if category is not None:
            doc.category = category.strip()
        if source_path is not None:
            doc.source_path = source_path
        if update_space:
            from app.services.spaces_service import resolve_event_space_id

            doc.event_space_id = await resolve_event_space_id(db, event_space_id)
        doc.updated_by_id = user.id
        doc.updated_at = utcnow()
        await db.commit()
        await db.refresh(doc)
        return doc

    if update_space:
        from app.services.spaces_service import resolve_event_space_id

        doc.event_space_id = await resolve_event_space_id(db, event_space_id)
    if title is not None:
        doc.title = title.strip()
    if category is not None:
        doc.category = category.strip()
    if content_md is not None:
        doc.content_md = content_md
    if tags is not None:
        doc.tags = tags
    if source_path is not None:
        doc.source_path = source_path

    if user.is_admin:
        if evidence_tag is not None:
            doc.evidence_tag = evidence_tag
        if status is not None:
            doc.status = status
    else:
        if evidence_tag is not None:
            doc.evidence_tag = "draft" if evidence_tag == "published" else evidence_tag

    now = utcnow()
    doc.version += 1
    doc.updated_by_id = user.id
    doc.updated_at = now

    rev = KbRevision(
        doc_id=doc.id,
        version=doc.version,
        content_md=doc.content_md,
        change_note=change_note or "Updated document",
        edited_by_id=user.id,
        created_at=now,
    )
    db.add(rev)
    await db.commit()
    await db.refresh(doc)

    # Best-effort embedding indexing (never blocks saving a KB doc if no API key is configured)
    try:
        from app.services.embeddings import ensure_document_embedding

        await ensure_document_embedding(db, doc, user=user, commit=True)
    except Exception:
        logger.warning(
            "Best-effort embedding generation failed for updated KB doc '%s'",
            doc.slug,
            exc_info=True,
        )

    return doc


async def approve_kb_document(
    db: AsyncSession,
    *,
    doc: KbDocument,
    admin_user: User,
    evidence_tag: str | None = None,
    change_note: str = "Approved by admin",
) -> KbDocument:
    now = utcnow()
    doc.status = "published"
    if doc.draft_title is not None:
        doc.title = doc.draft_title
    if doc.draft_content_md is not None:
        doc.content_md = doc.draft_content_md
    doc.draft_title = None
    doc.draft_content_md = None
    if evidence_tag is not None:
        doc.evidence_tag = evidence_tag
    doc.version += 1
    doc.updated_by_id = admin_user.id
    doc.updated_at = now

    rev = KbRevision(
        doc_id=doc.id,
        version=doc.version,
        content_md=doc.content_md,
        change_note=change_note or "Approved by admin",
        edited_by_id=admin_user.id,
        created_at=now,
    )
    db.add(rev)
    await db.commit()
    await db.refresh(doc)
    try:
        from app.services.embeddings import ensure_document_embedding

        await ensure_document_embedding(db, doc, user=admin_user, commit=True)
    except Exception:
        logger.warning("Embedding refresh failed after publish for '%s'", doc.slug, exc_info=True)
    return doc


async def reject_kb_document(
    db: AsyncSession,
    *,
    doc: KbDocument,
    admin_user: User,
    change_note: str = "Rejected during review",
    archive: bool = True,
) -> KbDocument:
    now = utcnow()
    if doc.has_draft:
        # Discard unpublished changes; the published version stays live.
        doc.draft_title = None
        doc.draft_content_md = None
        await db.commit()
        await db.refresh(doc)
        return doc
    if archive:
        doc.status = "archived"
    doc.version += 1
    doc.updated_by_id = admin_user.id
    doc.updated_at = now

    rev = KbRevision(
        doc_id=doc.id,
        version=doc.version,
        content_md=doc.content_md,
        change_note=change_note or "Rejected during review",
        edited_by_id=admin_user.id,
        created_at=now,
    )
    db.add(rev)
    await db.commit()
    await db.refresh(doc)
    return doc
