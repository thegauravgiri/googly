from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EventSpace
from app.security import GooglyError
from app.services.kb_service import slugify


async def get_space_by_id_or_slug(db: AsyncSession, id_or_slug: str) -> EventSpace | None:
    cleaned = (id_or_slug or "").strip()
    if not cleaned:
        return None
    res = await db.execute(
        select(EventSpace).where(
            or_(EventSpace.id == cleaned, EventSpace.slug == cleaned.lower())
        )
    )
    return res.scalar_one_or_none()


async def ensure_unique_space_slug(db: AsyncSession, desired_slug: str) -> str:
    base = slugify(desired_slug, max_length=110) or "event-space"
    if base in {"all", "chapter"}:
        base = f"{base}-event"
    candidate = base
    suffix = 2
    while True:
        res = await db.execute(select(EventSpace.id).where(EventSpace.slug == candidate))
        if res.scalar_one_or_none() is None:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


async def resolve_event_space_id(
    db: AsyncSession,
    raw_space: str | None,
) -> str | None:
    """Resolve an optional space UUID, slug, or 'chapter' -> EventSpace.id or None.

    Raises 404 SPACE_NOT_FOUND if a non-empty, non-chapter identifier does not exist.
    """
    if raw_space is None:
        return None
    cleaned = str(raw_space).strip()
    if not cleaned or cleaned.lower() in {"chapter", "none", "null"}:
        return None
    space = await get_space_by_id_or_slug(db, cleaned)
    if space is None:
        raise GooglyError(
            status_code=404,
            detail=f"Event space '{cleaned}' not found",
            code="SPACE_NOT_FOUND",
        )
    return space.id


async def resolve_space_filter(
    db: AsyncSession,
    space_id: str | None,
) -> tuple[str, str | None]:
    """Classify a query-param space filter into ('all'|'chapter'|'space'|'not_found', resolved_id)."""
    if space_id is None:
        return ("all", None)
    cleaned = str(space_id).strip()
    if not cleaned or cleaned.lower() == "all":
        return ("all", None)
    if cleaned.lower() == "chapter":
        return ("chapter", None)
    space = await get_space_by_id_or_slug(db, cleaned)
    if space is None:
        return ("not_found", None)
    return ("space", space.id)


def build_space_column_condition(
    column: Any,
    mode: str,
    resolved_id: str | None,
    *,
    include_chapter: bool = True,
) -> Any | None:
    """Return a SQLAlchemy WHERE clause for event_space_id filtering, or None for 'all'."""
    if mode == "all":
        return None
    if mode == "chapter":
        return column.is_(None)
    if mode == "not_found":
        return column == "__nonexistent_event_space__"
    if include_chapter:
        return or_(column == resolved_id, column.is_(None))
    return column == resolved_id


async def get_active_space_ids(db: AsyncSession) -> list[str]:
    """Return UUIDs of all active (non-archived) Event Spaces."""
    res = await db.execute(select(EventSpace.id).where(EventSpace.status == "active"))
    return list(res.scalars().all())


async def get_space_resource_counts(
    db: AsyncSession,
    space_ids: list[str],
) -> dict[str, dict[str, int]]:
    """Compute (kb_count, chat_count, memory_count, reference_count) for each space_id."""
    from app.models import Chat, KbDocument, Memory, Reference

    counts: dict[str, dict[str, int]] = {
        sid: {"kb_count": 0, "chat_count": 0, "memory_count": 0, "reference_count": 0}
        for sid in space_ids
    }
    if not space_ids:
        return counts

    kb_rows = (
        await db.execute(
            select(KbDocument.event_space_id, func.count(KbDocument.id))
            .where(KbDocument.event_space_id.in_(space_ids), KbDocument.status != "archived")
            .group_by(KbDocument.event_space_id)
        )
    ).all()
    for sid, cnt in kb_rows:
        if sid in counts:
            counts[sid]["kb_count"] = int(cnt)

    chat_rows = (
        await db.execute(
            select(Chat.event_space_id, func.count(Chat.id))
            .where(Chat.event_space_id.in_(space_ids))
            .group_by(Chat.event_space_id)
        )
    ).all()
    for sid, cnt in chat_rows:
        if sid in counts:
            counts[sid]["chat_count"] = int(cnt)

    mem_rows = (
        await db.execute(
            select(Memory.event_space_id, func.count(Memory.id))
            .where(Memory.event_space_id.in_(space_ids), Memory.scope == "global")
            .group_by(Memory.event_space_id)
        )
    ).all()
    for sid, cnt in mem_rows:
        if sid in counts:
            counts[sid]["memory_count"] = int(cnt)

    ref_rows = (
        await db.execute(
            select(Reference.event_space_id, func.count(Reference.id))
            .where(Reference.event_space_id.in_(space_ids))
            .group_by(Reference.event_space_id)
        )
    ).all()
    for sid, cnt in ref_rows:
        if sid in counts:
            counts[sid]["reference_count"] = int(cnt)

    return counts
