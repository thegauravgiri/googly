from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user, require_admin
from app.models import Chat, Memory, User, utcnow
from app.schemas import (
    MemoryCreateRequest,
    MemoryListOut,
    MemoryOut,
    MemoryPromoteRequest,
    MemoryUpdateRequest,
    serialize_memory,
)
from app.security import GooglyError
from app.services.memory_service import ensure_memory_embedding, search_memories
from app.services.spaces_service import (
    build_space_column_condition,
    resolve_event_space_id,
    resolve_space_filter,
)

router = APIRouter(prefix="/api/v1/memories", tags=["memories"])


@router.get("", response_model=MemoryListOut)
async def list_memories(
    scope: str = Query(default="all"),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None),
    pinned_only: bool = Query(default=False),
    space_id: str | None = Query(default=None),
    include_chapter: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryListOut:
    space_cond = None
    if space_id is not None:
        mode, resolved_id = await resolve_space_filter(db, space_id)
        space_cond = build_space_column_condition(
            Memory.event_space_id, mode, resolved_id, include_chapter=include_chapter
        )

    if scope == "user":
        # User personal memories are always returned regardless of space
        stmt = select(Memory).where(
            and_(Memory.scope == "user", Memory.owner_id == current_user.id)
        )
    elif scope == "global":
        global_cond = (
            and_(Memory.scope == "global", space_cond)
            if space_cond is not None
            else (Memory.scope == "global")
        )
        stmt = select(Memory).where(global_cond)
    else:
        global_cond = (
            and_(Memory.scope == "global", space_cond)
            if space_cond is not None
            else (Memory.scope == "global")
        )
        stmt = select(Memory).where(
            or_(
                global_cond,
                and_(Memory.scope == "user", Memory.owner_id == current_user.id),
            )
        )

    if q and q.strip():
        hits = await search_memories(
            db,
            user=current_user,
            query=q.strip(),
            scope=scope,
            category=category,
            space_id=space_id,
            include_chapter=include_chapter,
            pinned_only=pinned_only,
            limit=None,
            min_score=0.10,
            touch_access=False,
        )
        memories = [h.memory for h in hits]
    else:
        if category:
            stmt = stmt.where(Memory.category == category)
        if pinned_only:
            stmt = stmt.where(Memory.pinned.is_(True))

        stmt = stmt.order_by(Memory.pinned.desc(), Memory.updated_at.desc())
        res = await db.execute(stmt)
        memories = list(res.scalars().all())

    items = [serialize_memory(m) for m in memories]
    return MemoryListOut(items=items, total=len(items))


@router.post("", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
async def create_memory(
    payload: MemoryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryOut:
    if payload.scope == "global" and not current_user.is_admin:
        raise GooglyError(
            status_code=403,
            detail="Only workspace admins may create global memories or decisions",
            code="ADMIN_REQUIRED",
        )

    source_chat_id = payload.source_chat_id
    if source_chat_id:
        chat_res = await db.execute(select(Chat.id).where(Chat.id == source_chat_id))
        if chat_res.scalar_one_or_none() is None:
            source_chat_id = None

    resolved_space_id = await resolve_event_space_id(db, payload.event_space_id)

    now = utcnow()
    mem = Memory(
        scope=payload.scope,
        owner_id=current_user.id,
        category=payload.category.strip() or "general",
        content=payload.content.strip(),
        source_chat_id=source_chat_id,
        event_space_id=resolved_space_id,
        pinned=payload.pinned,
        created_at=now,
        updated_at=now,
    )
    db.add(mem)
    await db.commit()
    await db.refresh(mem)
    try:
        await ensure_memory_embedding(db, mem, user=current_user, commit=True)
    except Exception:
        pass
    return serialize_memory(mem)


@router.patch("/{memory_id}", response_model=MemoryOut)
async def update_memory(
    memory_id: str,
    payload: MemoryUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryOut:
    res = await db.execute(select(Memory).where(Memory.id == memory_id))
    mem = res.scalar_one_or_none()
    if mem is None:
        raise GooglyError(
            status_code=404,
            detail="Memory not found",
            code="MEMORY_NOT_FOUND",
        )

    if mem.scope == "global":
        if not current_user.is_admin:
            raise GooglyError(
                status_code=403,
                detail="Only workspace admins may edit global memories",
                code="ADMIN_REQUIRED",
            )
    elif mem.owner_id != current_user.id:
        raise GooglyError(
            status_code=403,
            detail="You may only edit your own personal memories",
            code="FORBIDDEN",
        )

    if payload.category is not None:
        mem.category = payload.category.strip()
    if payload.content is not None:
        mem.content = payload.content.strip()
    if payload.pinned is not None:
        mem.pinned = payload.pinned
    if "event_space_id" in payload.model_fields_set:
        mem.event_space_id = await resolve_event_space_id(db, payload.event_space_id)
    mem.updated_at = utcnow()

    await db.commit()
    await db.refresh(mem)
    try:
        await ensure_memory_embedding(db, mem, user=current_user, force=True, commit=True)
    except Exception:
        pass
    return serialize_memory(mem)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(
    memory_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    res = await db.execute(select(Memory).where(Memory.id == memory_id))
    mem = res.scalar_one_or_none()
    if mem is None:
        raise GooglyError(
            status_code=404,
            detail="Memory not found",
            code="MEMORY_NOT_FOUND",
        )

    if mem.scope == "global":
        if not current_user.is_admin:
            raise GooglyError(
                status_code=403,
                detail="Only workspace admins may delete global memories",
                code="ADMIN_REQUIRED",
            )
    elif mem.owner_id != current_user.id:
        raise GooglyError(
            status_code=403,
            detail="You may only delete your own personal memories",
            code="FORBIDDEN",
        )

    await db.delete(mem)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{memory_id}/promote",
    response_model=MemoryOut,
    status_code=status.HTTP_201_CREATED,
)
async def promote_memory_to_global(
    memory_id: str,
    payload: MemoryPromoteRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> MemoryOut:
    res = await db.execute(select(Memory).where(Memory.id == memory_id))
    src = res.scalar_one_or_none()
    if src is None:
        raise GooglyError(
            status_code=404,
            detail="Memory not found",
            code="MEMORY_NOT_FOUND",
        )
    if src.scope == "user" and src.owner_id != admin.id:
        raise GooglyError(
            status_code=403,
            detail="Cannot promote another user's private memory",
            code="FORBIDDEN",
        )

    target_space_id = (
        await resolve_event_space_id(db, payload.event_space_id)
        if "event_space_id" in payload.model_fields_set
        else src.event_space_id
    )
    now = utcnow()
    promoted = Memory(
        scope="global",
        owner_id=admin.id,
        category=(payload.category or src.category or "general").strip(),
        content=src.content,
        source_chat_id=src.source_chat_id,
        event_space_id=target_space_id,
        pinned=payload.pinned,
        created_at=now,
        updated_at=now,
    )
    db.add(promoted)
    await db.commit()
    await db.refresh(promoted)
    return serialize_memory(promoted)
