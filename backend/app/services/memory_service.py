from __future__ import annotations

import hashlib
import logging
import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Chat, Memory, User, ensure_utc, utcnow
from app.security import GooglyError
from app.services import embeddings as embeddings_mod
from app.services.kb_service import tokenize
from app.services.spaces_service import (
    build_space_column_condition,
    get_active_space_ids,
    resolve_event_space_id,
    resolve_space_filter,
)

logger = logging.getLogger("googly.memory")

_SECRET_RE = re.compile(
    r"(?:AIzaSy[A-Za-z0-9_-]{20,}|GOCSPX-[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)

_EXACT_CONVERSATIONAL: frozenset[str] = frozenset(
    {
        "hi",
        "hii",
        "hiii",
        "hello",
        "hey",
        "heya",
        "hiya",
        "yo",
        "sup",
        "namaste",
        "namaskar",
        "good morning",
        "good afternoon",
        "good evening",
        "good night",
        "gm",
        "gn",
        "thanks",
        "thank you",
        "thank u",
        "thx",
        "ty",
        "thank you so much",
        "thanks a lot",
        "ok",
        "okay",
        "k",
        "kk",
        "alright",
        "cool",
        "nice",
        "great",
        "awesome",
        "perfect",
        "got it",
        "understood",
        "noted",
        "sounds good",
        "sure",
        "bye",
        "goodbye",
        "see ya",
        "see you",
        "cya",
        "how are you",
        "how r u",
        "how are u",
        "whats up",
        "what's up",
        "who are you",
        "test",
        "testing",
        "ping",
        "hello there",
        "hi there",
        "hey there",
        "hi googly",
        "hello googly",
        "hey googly",
        "thanks googly",
        "thank you googly",
    }
)

_GREETING_LEAD_RE = re.compile(
    r"^(?:hi+|hey+|hello+|yo|sup|namaste|namaskar|thanks|thank you|ok|okay|bye|goodbye)"
    r"(?:\s+(?:there|team|everyone|all|googly|friend|bro|mate|sir|mam|ma'am))?$"
)


@dataclass
class MemorySearchHit:
    memory: Memory
    score: float
    lexical_score: float = 0.0
    semantic_score: float = 0.0


def is_conversational_message(text: str) -> bool:
    """Return True for empty messages, pure greetings, pleasantries, or short acknowledgments."""
    raw = (text or "").strip()
    if not raw:
        return True
    cleaned = re.sub(r"[^\w\s']", " ", raw.lower())
    normalized = re.sub(r"\s+", " ", cleaned).strip()
    if not normalized or len(normalized) <= 1:
        return True
    if normalized in _EXACT_CONVERSATIONAL:
        return True
    if _GREETING_LEAD_RE.match(normalized):
        return True
    return False


def contains_secret(content: str) -> bool:
    """Reject raw API keys, OAuth secrets, and private keys from being saved to memory."""
    return bool(_SECRET_RE.search(content or ""))


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (text or "").lower())).strip()


def compute_memory_hash(category: str, content: str) -> str:
    raw = f"{(category or 'general').strip().lower()}::{(content or '').strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def ensure_memory_embedding(
    db: AsyncSession,
    mem: Memory,
    user: User | None = None,
    *,
    force: bool = False,
    commit: bool = False,
) -> bool:
    """Compute and attach an embedding vector to a Memory if missing or stale (best-effort)."""
    target_model = (settings.embedding_model or "gemini-embedding-001").strip()
    content_hash = compute_memory_hash(mem.category, mem.content)

    if (
        not force
        and mem.embedding_json
        and mem.embedding_model == target_model
        and mem.embedding_content_hash == content_hash
    ):
        return False

    embed_input = f"[{mem.category}] {mem.content}".strip()
    result = await embeddings_mod.embed_text(
        db,
        user,
        embed_input,
        task_type="RETRIEVAL_DOCUMENT",
    )
    if result is None:
        return False

    vec, used_model = result
    mem.set_embedding(vec, used_model, content_hash)
    if commit:
        await db.commit()
    return True


def _jaccard_similarity(a: str, b: str) -> float:
    ta = set(tokenize(a))
    tb = set(tokenize(b))
    if len(ta) < 3 or len(tb) < 3:
        return 0.0
    union = ta | tb
    return len(ta & tb) / len(union) if union else 0.0


async def upsert_memory(
    db: AsyncSession,
    *,
    user: User,
    content: str,
    scope: str = "user",
    category: str | None = None,
    pinned: bool = False,
    source_chat_id: str | None = None,
    event_space_id: str | None = None,
) -> tuple[Memory, str]:
    """Create or intelligently update/deduplicate a personal or global memory.

    Returns ``(memory, action)`` where ``action`` is ``"created"`` or ``"updated"``.
    """
    if scope not in {"user", "global"}:
        raise GooglyError(
            status_code=422,
            detail="Memory scope must be 'user' or 'global'",
            code="INVALID_MEMORY_SCOPE",
        )
    if scope == "global" and not user.is_admin:
        raise GooglyError(
            status_code=403,
            detail="Only workspace admins may save global workspace memories",
            code="ADMIN_REQUIRED",
        )

    cleaned = (content or "").strip()
    if not cleaned:
        raise GooglyError(
            status_code=422,
            detail="Memory content cannot be empty",
            code="EMPTY_MEMORY",
        )
    if contains_secret(cleaned):
        raise GooglyError(
            status_code=422,
            detail="Memory cannot contain raw API keys, tokens, or private keys",
            code="SECRET_NOT_ALLOWED",
        )

    effective_cat = (category or ("guardrail" if scope == "global" else "preference")).strip() or "general"
    resolved_space_id = await resolve_event_space_id(db, event_space_id)

    valid_chat_id = source_chat_id
    if valid_chat_id:
        c_res = await db.execute(select(Chat.id).where(Chat.id == valid_chat_id))
        if c_res.scalar_one_or_none() is None:
            valid_chat_id = None

    # Best-effort embedding for candidate before deduplication check
    embed_res = await embeddings_mod.embed_text(
        db,
        user,
        f"[{effective_cat}] {cleaned}",
        task_type="RETRIEVAL_DOCUMENT",
    )
    cand_vec = embed_res[0] if embed_res else None
    cand_model = embed_res[1] if embed_res else None
    cand_hash = compute_memory_hash(effective_cat, cleaned)

    # Query existing memories in matching scope (+ owner for personal) & event space
    stmt = select(Memory).where(Memory.scope == scope)
    if scope == "user":
        stmt = stmt.where(Memory.owner_id == user.id)
    if resolved_space_id is None:
        stmt = stmt.where(Memory.event_space_id.is_(None))
    else:
        stmt = stmt.where(Memory.event_space_id == resolved_space_id)

    existing_rows = list((await db.execute(stmt)).scalars().all())
    norm_cand = _norm_text(cleaned)

    matched: Memory | None = None
    best_sim = 0.0
    for ex in existing_rows:
        if _norm_text(ex.content) == norm_cand:
            matched = ex
            best_sim = 1.0
            break
        jac = _jaccard_similarity(cleaned, ex.content)
        if jac >= 0.80 and jac > best_sim:
            matched = ex
            best_sim = jac
        if cand_vec is not None and ex.embedding_vector is not None:
            sem = embeddings_mod.cosine_similarity(cand_vec, ex.embedding_vector)
            if sem >= 0.86 and sem > best_sim:
                matched = ex
                best_sim = sem

    now = utcnow()
    if matched is not None:
        matched.content = cleaned
        matched.category = effective_cat
        matched.pinned = bool(matched.pinned or pinned)
        if valid_chat_id:
            matched.source_chat_id = valid_chat_id
        matched.updated_at = now
        if cand_vec is not None:
            matched.set_embedding(cand_vec, cand_model, cand_hash)
        await db.commit()
        await db.refresh(matched)
        return matched, "updated"

    mem = Memory(
        scope=scope,
        owner_id=user.id,
        category=effective_cat,
        content=cleaned,
        source_chat_id=valid_chat_id,
        event_space_id=resolved_space_id,
        pinned=bool(pinned),
        created_at=now,
        updated_at=now,
    )
    if cand_vec is not None:
        mem.set_embedding(cand_vec, cand_model, cand_hash)
    db.add(mem)
    await db.commit()
    await db.refresh(mem)
    return mem, "created"


async def update_memory_record(
    db: AsyncSession,
    *,
    user: User,
    memory_id: str,
    content: str | None = None,
    category: str | None = None,
    pinned: bool | None = None,
) -> Memory:
    """Update an existing memory in place with strict ownership/admin RBAC."""
    res = await db.execute(select(Memory).where(Memory.id == memory_id))
    mem = res.scalar_one_or_none()
    if mem is None:
        raise GooglyError(status_code=404, detail="Memory not found", code="MEMORY_NOT_FOUND")

    if mem.scope == "global":
        if not user.is_admin:
            raise GooglyError(
                status_code=403,
                detail="Only workspace admins may edit global memories",
                code="ADMIN_REQUIRED",
            )
    elif mem.owner_id != user.id:
        raise GooglyError(
            status_code=403,
            detail="You may only edit your own personal memories",
            code="FORBIDDEN",
        )

    if content is not None:
        cleaned = content.strip()
        if not cleaned:
            raise GooglyError(status_code=422, detail="Memory content cannot be empty", code="EMPTY_MEMORY")
        if contains_secret(cleaned):
            raise GooglyError(
                status_code=422,
                detail="Memory cannot contain raw API keys, tokens, or private keys",
                code="SECRET_NOT_ALLOWED",
            )
        mem.content = cleaned
    if category is not None and category.strip():
        mem.category = category.strip()
    if pinned is not None:
        mem.pinned = bool(pinned)
    mem.updated_at = utcnow()

    await db.commit()
    await db.refresh(mem)
    try:
        await ensure_memory_embedding(db, mem, user=user, force=True, commit=True)
    except Exception:
        logger.debug("Best-effort embedding refresh failed for memory '%s'", mem.id, exc_info=True)
    return mem


async def delete_memory_record(
    db: AsyncSession,
    *,
    user: User,
    memory_id: str,
) -> dict[str, Any]:
    """Delete/forget an existing memory with strict ownership/admin RBAC."""
    res = await db.execute(select(Memory).where(Memory.id == memory_id))
    mem = res.scalar_one_or_none()
    if mem is None:
        raise GooglyError(status_code=404, detail="Memory not found", code="MEMORY_NOT_FOUND")

    if mem.scope == "global":
        if not user.is_admin:
            raise GooglyError(
                status_code=403,
                detail="Only workspace admins may delete global memories",
                code="ADMIN_REQUIRED",
            )
    elif mem.owner_id != user.id:
        raise GooglyError(
            status_code=403,
            detail="You may only delete your own personal memories",
            code="FORBIDDEN",
        )

    old_content = mem.content
    await db.delete(mem)
    await db.commit()
    return {"deleted": True, "id": memory_id, "content": old_content}


async def _build_memory_visibility_condition(
    db: AsyncSession,
    *,
    user: User,
    scope: str = "all",
    space_id: str | None = None,
    include_chapter: bool = True,
    exclude_archived_spaces: bool = False,
) -> Any:
    space_cond = None
    if space_id is not None:
        mode, resolved_id = await resolve_space_filter(db, space_id)
        space_cond = build_space_column_condition(
            Memory.event_space_id, mode, resolved_id, include_chapter=include_chapter
        )
    elif exclude_archived_spaces:
        active_ids = await get_active_space_ids(db)
        if active_ids:
            space_cond = or_(Memory.event_space_id.is_(None), Memory.event_space_id.in_(active_ids))
        else:
            space_cond = Memory.event_space_id.is_(None)

    global_cond = (
        and_(Memory.scope == "global", space_cond) if space_cond is not None else (Memory.scope == "global")
    )
    user_cond = and_(Memory.scope == "user", Memory.owner_id == user.id)

    if scope == "user":
        return user_cond
    if scope == "global":
        return global_cond
    return or_(global_cond, user_cond)


def _recency_score(mem: Memory, now: datetime) -> float:
    ts = ensure_utc(mem.updated_at) or ensure_utc(mem.created_at) or now
    age_days = max(0.0, (now - ts).total_seconds() / 86400.0)
    return math.exp(-age_days / 60.0)


def _lexical_memory_score(mem: Memory, query: str, query_tokens: list[str]) -> float:
    q_l = (query or "").strip().lower()
    if not q_l:
        return 0.0
    text = f"{mem.category} {mem.content}".lower()
    if q_l in text:
        base = 1.0
    else:
        base = 0.0
    if not query_tokens:
        return base
    mem_tokens = set(tokenize(text))
    overlap = sum(1 for t in query_tokens if t in mem_tokens)
    tok_ratio = overlap / len(set(query_tokens))
    return min(1.0, max(base, tok_ratio))


async def search_memories(
    db: AsyncSession,
    *,
    user: User,
    query: str,
    scope: str = "all",
    category: str | None = None,
    space_id: str | None = None,
    include_chapter: bool = True,
    exclude_archived_spaces: bool = False,
    include_pinned: bool = True,
    pinned_only: bool = False,
    limit: int | None = 6,
    min_score: float = 0.15,
    touch_access: bool = False,
    allow_lazy_embed: bool = False,
) -> list[MemorySearchHit]:
    """Hybrid semantic + lexical + recency retrieval across visible memories."""
    vis_cond = await _build_memory_visibility_condition(
        db,
        user=user,
        scope=scope,
        space_id=space_id,
        include_chapter=include_chapter,
        exclude_archived_spaces=exclude_archived_spaces,
    )
    stmt = select(Memory).where(vis_cond)
    if category:
        stmt = stmt.where(Memory.category == category)
    if not include_pinned:
        stmt = stmt.where(Memory.pinned.is_(False))
    elif pinned_only:
        stmt = stmt.where(Memory.pinned.is_(True))
    stmt = stmt.order_by(Memory.pinned.desc(), Memory.updated_at.desc())

    candidates = list((await db.execute(stmt)).scalars().all())
    if not candidates:
        return []

    cleaned_q = (query or "").strip()
    now = datetime.now(timezone.utc)
    if not cleaned_q:
        hits = [
            MemorySearchHit(memory=m, score=_recency_score(m, now) + (0.05 if m.pinned else 0.0))
            for m in candidates
        ]
        return hits[:limit] if limit is not None else hits

    # Only compute query/lazy embeddings if lazy indexing is requested or any candidate already has an embedding.
    query_vec: list[float] | None = None
    if allow_lazy_embed or any(m.embedding_vector is not None for m in candidates):
        try:
            q_emb = await embeddings_mod.embed_text(
                db,
                user,
                cleaned_q,
                task_type="RETRIEVAL_QUERY",
            )
            if q_emb is not None:
                query_vec = q_emb[0]
        except Exception:
            query_vec = None

    if allow_lazy_embed and query_vec is not None:
        lazy_count = 0
        for m in candidates:
            if lazy_count >= 5:
                break
            if m.embedding_vector is None:
                try:
                    ok = await ensure_memory_embedding(db, m, user=user, commit=False)
                    if ok:
                        lazy_count += 1
                except Exception:
                    break
        if lazy_count > 0:
            try:
                await db.commit()
            except Exception:
                pass

    q_tokens = tokenize(cleaned_q)
    has_any_vec = query_vec is not None and any(m.embedding_vector is not None for m in candidates)

    scored: list[MemorySearchHit] = []
    for m in candidates:
        lex = _lexical_memory_score(m, cleaned_q, q_tokens)
        m_vec = m.embedding_vector if query_vec is not None else None
        sem = (
            max(0.0, embeddings_mod.cosine_similarity(query_vec, m_vec))
            if (query_vec is not None and m_vec is not None)
            else 0.0
        )
        rec = _recency_score(m, now)
        relevant = lex > 0.0 or sem >= 0.25
        if has_any_vec:
            total = 0.55 * sem + 0.35 * lex + (0.10 * rec if relevant else 0.0)
        else:
            total = (0.85 * lex + 0.15 * rec) if lex > 0.0 else 0.0

        if include_pinned and m.pinned and relevant:
            total += 0.05

        if total >= min_score:
            scored.append(
                MemorySearchHit(
                    memory=m,
                    score=round(total, 4),
                    lexical_score=round(lex, 4),
                    semantic_score=round(sem, 4),
                )
            )

    scored.sort(
        key=lambda h: (
            -h.score,
            -(1 if h.memory.pinned else 0),
            -(ensure_utc(h.memory.updated_at).timestamp() if ensure_utc(h.memory.updated_at) else 0.0),
        )
    )
    top_hits = scored[:limit] if limit is not None else scored

    if touch_access and top_hits:
        touch_ts = utcnow()
        for h in top_hits:
            h.memory.last_accessed_at = touch_ts
            h.memory.access_count = int(h.memory.access_count or 0) + 1
        try:
            await db.commit()
        except Exception:
            pass

    return top_hits


async def select_memories_for_context(
    db: AsyncSession,
    *,
    user: User,
    chat: Chat,
    user_prompt: str,
    active_space_ids: list[str] | None = None,
) -> tuple[list[Memory], list[Memory], list[Memory]]:
    """Tier 1 (Pinned/Core) + Tier 2 (Relevant Unpinned) memory selection for chat context."""
    exclude_archived = chat.event_space_id is None
    pinned_vis = await _build_memory_visibility_condition(
        db,
        user=user,
        scope="all",
        space_id=chat.event_space_id,
        include_chapter=True,
        exclude_archived_spaces=exclude_archived,
    )
    pinned_res = await db.execute(
        select(Memory)
        .where(pinned_vis, Memory.pinned.is_(True))
        .order_by(Memory.updated_at.desc())
    )
    pinned_rows = list(pinned_res.scalars().all())
    global_pinned = [m for m in pinned_rows if m.scope == "global"][:12]
    user_pinned = [m for m in pinned_rows if m.scope == "user"][:12]

    if is_conversational_message(user_prompt):
        return global_pinned, user_pinned, []

    hits = await search_memories(
        db,
        user=user,
        query=user_prompt,
        scope="all",
        space_id=chat.event_space_id,
        include_chapter=True,
        exclude_archived_spaces=exclude_archived,
        include_pinned=False,
        limit=5,
        min_score=0.22,
        touch_access=False,
        allow_lazy_embed=False,
    )
    return global_pinned, user_pinned, [h.memory for h in hits]
