from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user, require_admin
from app.models import (
    Chat,
    ChatAsset,
    EventSpace,
    KbDocument,
    Memory,
    Reference,
    Skill,
    User,
    utcnow,
)
from app.schemas import (
    EventSpaceCreateRequest,
    EventSpaceListOut,
    EventSpaceOut,
    EventSpaceUpdateRequest,
    serialize_event_space,
)
from app.security import GooglyError
from app.services.kb_service import slugify
from app.services.spaces_service import (
    ensure_unique_space_slug,
    get_space_by_id_or_slug,
    get_space_resource_counts,
)

router = APIRouter(prefix="/api/v1/spaces", tags=["spaces"])

VALID_SPACE_STATUSES = {"active", "archived"}


@router.get("", response_model=EventSpaceListOut)
async def list_event_spaces(
    include_archived: bool = Query(default=False),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EventSpaceListOut:
    stmt = select(EventSpace)
    if not include_archived:
        stmt = stmt.where(EventSpace.status != "archived")
    stmt = stmt.order_by(EventSpace.is_default.desc(), EventSpace.created_at.asc())
    spaces = list((await db.execute(stmt)).scalars().all())

    counts_map = await get_space_resource_counts(db, [s.id for s in spaces])
    items = [
        serialize_event_space(s, **counts_map.get(s.id, {}))
        for s in spaces
    ]
    return EventSpaceListOut(items=items, total=len(items))


@router.post("", response_model=EventSpaceOut, status_code=status.HTTP_201_CREATED)
async def create_event_space(
    payload: EventSpaceCreateRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> EventSpaceOut:
    status_val = (payload.status or "active").strip().lower()
    if status_val not in VALID_SPACE_STATUSES:
        raise GooglyError(
            status_code=422,
            detail="Event space status must be 'active' or 'archived'",
            code="INVALID_SPACE_STATUS",
        )

    if payload.slug and payload.slug.strip():
        desired = slugify(payload.slug, max_length=120)
        if desired in {"all", "chapter"}:
            raise GooglyError(
                status_code=422,
                detail=f"Slug '{desired}' is reserved",
                code="RESERVED_SLUG",
            )
        existing = await get_space_by_id_or_slug(db, desired)
        if existing is not None:
            raise GooglyError(
                status_code=409,
                detail=f"Event space with slug '{desired}' already exists",
                code="DUPLICATE_SLUG",
            )
        final_slug = desired
    else:
        final_slug = await ensure_unique_space_slug(db, payload.name)

    now = utcnow()
    if payload.is_default:
        # Clear is_default on other spaces via ORM so Firestore stays in sync
        other_defaults = (
            await db.execute(select(EventSpace).where(EventSpace.is_default.is_(True)))
        ).scalars().all()
        for other in other_defaults:
            other.is_default = False
            other.updated_at = now

    space = EventSpace(
        slug=final_slug,
        name=payload.name.strip(),
        description=payload.description.strip(),
        event_dates=payload.event_dates.strip(),
        venue=payload.venue.strip(),
        brand_guidelines_md=payload.brand_guidelines_md.strip(),
        accent_color=(payload.accent_color or "#1a73e8").strip() or "#1a73e8",
        status=status_val,
        is_default=bool(payload.is_default),
        created_by_id=admin.id,
        created_at=now,
        updated_at=now,
    )
    db.add(space)
    await db.commit()
    await db.refresh(space)
    return serialize_event_space(space)


@router.get("/{id_or_slug}", response_model=EventSpaceOut)
async def get_event_space(
    id_or_slug: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EventSpaceOut:
    space = await get_space_by_id_or_slug(db, id_or_slug)
    if space is None:
        raise GooglyError(
            status_code=404,
            detail=f"Event space '{id_or_slug}' not found",
            code="SPACE_NOT_FOUND",
        )
    counts_map = await get_space_resource_counts(db, [space.id])
    return serialize_event_space(space, **counts_map.get(space.id, {}))


@router.patch("/{id_or_slug}", response_model=EventSpaceOut)
async def update_event_space(
    id_or_slug: str,
    payload: EventSpaceUpdateRequest,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> EventSpaceOut:
    space = await get_space_by_id_or_slug(db, id_or_slug)
    if space is None:
        raise GooglyError(
            status_code=404,
            detail=f"Event space '{id_or_slug}' not found",
            code="SPACE_NOT_FOUND",
        )

    now = utcnow()
    if payload.name is not None:
        space.name = payload.name.strip()
    if payload.description is not None:
        space.description = payload.description.strip()
    if payload.event_dates is not None:
        space.event_dates = payload.event_dates.strip()
    if payload.venue is not None:
        space.venue = payload.venue.strip()
    if payload.brand_guidelines_md is not None:
        space.brand_guidelines_md = payload.brand_guidelines_md.strip()
    if payload.accent_color is not None:
        space.accent_color = payload.accent_color.strip() or "#1a73e8"
    if payload.status is not None:
        status_val = payload.status.strip().lower()
        if status_val not in VALID_SPACE_STATUSES:
            raise GooglyError(
                status_code=422,
                detail="Event space status must be 'active' or 'archived'",
                code="INVALID_SPACE_STATUS",
            )
        space.status = status_val
    if payload.is_default is not None:
        if payload.is_default:
            other_defaults = (
                await db.execute(
                    select(EventSpace).where(
                        EventSpace.is_default.is_(True),
                        EventSpace.id != space.id,
                    )
                )
            ).scalars().all()
            for other in other_defaults:
                other.is_default = False
                other.updated_at = now
        space.is_default = bool(payload.is_default)

    space.updated_at = now
    await db.commit()
    await db.refresh(space)
    counts_map = await get_space_resource_counts(db, [space.id])
    return serialize_event_space(space, **counts_map.get(space.id, {}))


@router.delete("/{id_or_slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event_space(
    id_or_slug: str,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    space = await get_space_by_id_or_slug(db, id_or_slug)
    if space is None:
        raise GooglyError(
            status_code=404,
            detail=f"Event space '{id_or_slug}' not found",
            code="SPACE_NOT_FOUND",
        )

    # Unlink all child rows to Chapter-wide (None) via ORM updates so Firestore stays in sync!
    for model_cls in (KbDocument, Skill, Reference, Memory, Chat, ChatAsset):
        linked_rows = (
            await db.execute(select(model_cls).where(model_cls.event_space_id == space.id))
        ).scalars().all()
        for row in linked_rows:
            row.event_space_id = None

    await db.flush()
    await db.delete(space)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
