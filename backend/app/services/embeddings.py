from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import os
import time
from collections import OrderedDict
from collections.abc import Sequence
from typing import Any

from google.genai import types
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import KbDocument, User
from app.security import GooglyError, secret_vault
from app.services.ai_provider import (
    ResolvedAiCredentials,
    create_genai_client,
    get_workspace_settings,
    resolve_ai_credentials,
)

logger = logging.getLogger("googly.embeddings")

QUERY_CACHE_MAX_SIZE = 256
QUERY_CACHE_TTL_SECONDS = 600.0

# In-memory TTL + LRU cache keyed by (model, dims, query.strip().lower())
# Value: (expires_at_monotonic, normalized_vector)
_QUERY_CACHE: OrderedDict[tuple[str, int, str], tuple[float, list[float]]] = OrderedDict()


def clear_query_embedding_cache() -> None:
    """Clear the in-memory query embedding TTL/LRU cache."""
    _QUERY_CACHE.clear()


def _cache_get(key: tuple[str, int, str]) -> list[float] | None:
    entry = _QUERY_CACHE.get(key)
    if entry is None:
        return None
    expires_at, vec = entry
    if time.monotonic() >= expires_at:
        _QUERY_CACHE.pop(key, None)
        return None
    _QUERY_CACHE.move_to_end(key)
    return list(vec)


def _cache_set(key: tuple[str, int, str], vec: list[float]) -> None:
    now = time.monotonic()
    # Evict expired entries opportunistically if cache is full
    if len(_QUERY_CACHE) >= QUERY_CACHE_MAX_SIZE and key not in _QUERY_CACHE:
        expired_keys = [k for k, (exp, _) in _QUERY_CACHE.items() if now >= exp]
        for ek in expired_keys:
            _QUERY_CACHE.pop(ek, None)
        while len(_QUERY_CACHE) >= QUERY_CACHE_MAX_SIZE:
            _QUERY_CACHE.popitem(last=False)
    _QUERY_CACHE[key] = (now + QUERY_CACHE_TTL_SECONDS, list(vec))
    _QUERY_CACHE.move_to_end(key)


def compute_doc_embedding_hash(
    title: str,
    category: str,
    tags: Sequence[str] | None,
    content_md: str,
) -> str:
    """Return a deterministic SHA-256 hex digest of the semantic document fields."""
    payload = {
        "title": (title or "").strip(),
        "category": (category or "").strip(),
        "tags": [str(t).strip() for t in (tags or []) if str(t).strip()],
        "content_md": content_md or "",
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def prepare_doc_embedding_text(
    title: str,
    category: str,
    tags: Sequence[str] | None,
    content_md: str,
    model: str | None = None,
) -> str:
    """Build clean structured text for embedding and safely truncate for model token limits."""
    active_model = (model or settings.embedding_model or "gemini-embedding-001").strip().lower()
    # gemini-embedding-2 supports 8,192 tokens (~24,000 chars); gemini-embedding-001 supports 2,048 tokens (~6,400 chars)
    max_chars = 24000 if "embedding-2" in active_model else 6400

    clean_title = (title or "").strip()
    clean_category = (category or "").strip()
    clean_tags = ", ".join(str(t).strip() for t in (tags or []) if str(t).strip())
    clean_body = (content_md or "").strip()

    header_lines: list[str] = []
    if clean_title:
        header_lines.append(f"Title: {clean_title}")
    if clean_category:
        header_lines.append(f"Category: {clean_category}")
    if clean_tags:
        header_lines.append(f"Tags: {clean_tags}")

    header = "\n".join(header_lines)
    if clean_body:
        text = f"{header}\n\nContent:\n{clean_body}" if header else clean_body
    else:
        text = header

    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip()


def l2_normalize(vec: Sequence[float]) -> list[float]:
    """L2-normalize a vector (essential for truncated Matryoshka embeddings such as 768-dim)."""
    floats = [float(x) for x in vec]
    if not floats:
        return []
    norm = math.sqrt(sum(x * x for x in floats))
    if norm <= 0.0:
        return [0.0] * len(floats)
    return [x / norm for x in floats]


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Compute pure-Python cosine similarity over vectors (zero numpy dependency)."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    norm_a_sq = 0.0
    norm_b_sq = 0.0
    for x, y in zip(a, b):
        fx = float(x)
        fy = float(y)
        dot += fx * fy
        norm_a_sq += fx * fx
        norm_b_sq += fy * fy
    if norm_a_sq <= 0.0 or norm_b_sq <= 0.0:
        return 0.0
    sim = dot / math.sqrt(norm_a_sq * norm_b_sq)
    return max(-1.0, min(1.0, sim))


async def _resolve_embedding_credentials(
    db: AsyncSession,
    user: User | None,
) -> ResolvedAiCredentials | None:
    """Resolve Gemini credentials without raising if none are configured."""
    if user is not None:
        try:
            resolved = await resolve_ai_credentials(db, user)
        except GooglyError:
            return None
        if resolved is None or resolved.source == "none":
            return None
        return resolved

    # Fallback resolution when no user context is passed (Workspace Key -> env fallback)
    try:
        ws = await get_workspace_settings(db)
        if ws.workspace_gemini_key_enc:
            key = secret_vault.decrypt(ws.workspace_gemini_key_enc).strip()
            if key:
                return ResolvedAiCredentials(source="workspace_key", api_key=key)
    except Exception:
        logger.debug("Unable to read workspace Gemini key for embeddings", exc_info=True)

    env_key = (settings.fallback_gemini_api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if env_key:
        return ResolvedAiCredentials(source="env_fallback", api_key=env_key)

    return None


async def embed_text(
    db: AsyncSession,
    user: User | None,
    text: str,
    *,
    task_type: str,
    title: str | None = None,
) -> tuple[list[float], str] | None:
    """Embed text using configured Gemini embedding model (default: gemini-embedding-001).

    Returns `(l2_normalized_vector, model_name)` or `None` cleanly if no credentials are
    configured or a transient API/network error occurs.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return None

    model = (settings.embedding_model or "gemini-embedding-001").strip()
    dims = int(settings.embedding_dimensions or 768)

    cache_key: tuple[str, int, str] | None = None
    if task_type == "RETRIEVAL_QUERY":
        cache_key = (model, dims, cleaned.lower())
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached, model

    resolved = await _resolve_embedding_credentials(db, user)
    if resolved is None or resolved.source == "none":
        return None

    try:
        try:
            client = create_genai_client(resolved, timeout_ms=10_000, retry_attempts=1)
        except TypeError:
            client = create_genai_client(resolved)
        config = types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=dims,
            title=title if task_type == "RETRIEVAL_DOCUMENT" and title else None,
        )
        res = await asyncio.to_thread(
            client.models.embed_content,
            model=model,
            contents=cleaned,
            config=config,
        )
        embeddings = getattr(res, "embeddings", None) or []
        if not embeddings:
            logger.warning("Gemini embed_content returned empty embeddings list for model=%s", model)
            return None
        raw_values = getattr(embeddings[0], "values", None)
        if not raw_values:
            logger.warning("Gemini embed_content returned empty vector values for model=%s", model)
            return None

        vec = l2_normalize(raw_values)
        if not vec:
            return None

        if cache_key is not None:
            _cache_set(cache_key, vec)
        return vec, model
    except Exception as exc:
        logger.warning(
            "Gemini embedding request failed (model=%s, task_type=%s): %s",
            model,
            task_type,
            exc,
        )
        return None


async def ensure_document_embedding(
    db: AsyncSession,
    doc: KbDocument,
    user: User | None = None,
    *,
    force: bool = False,
    commit: bool = False,
) -> bool:
    """Compute and store a document's embedding only if missing, stale, or model-changed."""
    target_model = (settings.embedding_model or "gemini-embedding-001").strip()
    content_hash = compute_doc_embedding_hash(
        doc.title,
        doc.category,
        doc.tags,
        doc.content_md,
    )

    if (
        not force
        and doc.embedding_json
        and doc.embedding_model == target_model
        and doc.embedding_content_hash == content_hash
    ):
        return False

    doc_text = prepare_doc_embedding_text(
        doc.title,
        doc.category,
        doc.tags,
        doc.content_md,
        model=target_model,
    )
    result = await embed_text(
        db,
        user,
        doc_text,
        task_type="RETRIEVAL_DOCUMENT",
        title=doc.title,
    )
    if result is None:
        return False

    vec, used_model = result
    doc.set_embedding(vec, used_model, content_hash)
    if commit:
        await db.commit()
    return True


async def reindex_missing_embeddings(
    db: AsyncSession,
    user: User | None = None,
    *,
    force: bool = False,
    limit: int = 50,
    space_id: str | None = None,
) -> dict[str, Any]:
    """Reindex KB documents with missing, stale, or outdated-model embeddings."""
    from app.services.spaces_service import build_space_column_condition, resolve_space_filter

    target_model = (settings.embedding_model or "gemini-embedding-001").strip()
    target_dims = int(settings.embedding_dimensions or 768)

    stmt = select(KbDocument).order_by(KbDocument.updated_at.desc())
    if space_id is not None:
        mode, resolved_space_id = await resolve_space_filter(db, space_id)
        space_cond = build_space_column_condition(
            KbDocument.event_space_id,
            mode,
            resolved_space_id,
            include_chapter=False,
        )
        if space_cond is not None:
            stmt = stmt.where(space_cond)

    res = await db.execute(stmt)
    docs = list(res.scalars().all())

    indexed = 0
    skipped = 0
    failed = 0
    total_checked = 0
    attempted = 0
    effective_limit = max(1, int(limit))

    for doc in docs:
        content_hash = compute_doc_embedding_hash(
            doc.title,
            doc.category,
            doc.tags,
            doc.content_md,
        )
        is_fresh = (
            bool(doc.embedding_json)
            and doc.embedding_model == target_model
            and doc.embedding_content_hash == content_hash
        )
        if not force and is_fresh:
            total_checked += 1
            skipped += 1
            continue

        if attempted >= effective_limit:
            break

        total_checked += 1
        attempted += 1
        try:
            doc_text = prepare_doc_embedding_text(
                doc.title,
                doc.category,
                doc.tags,
                doc.content_md,
                model=target_model,
            )
            emb_res = await embed_text(
                db,
                user,
                doc_text,
                task_type="RETRIEVAL_DOCUMENT",
                title=doc.title,
            )
            if emb_res is None:
                failed += 1
                continue
            vec, used_model = emb_res
            doc.set_embedding(vec, used_model, content_hash)
            indexed += 1
        except Exception:
            logger.warning("Failed to reindex embedding for KB doc '%s'", doc.slug, exc_info=True)
            failed += 1

    if indexed > 0:
        await db.commit()

    return {
        "model": target_model,
        "dimensions": target_dims,
        "indexed": indexed,
        "skipped": skipped,
        "failed": failed,
        "total_checked": total_checked,
    }
