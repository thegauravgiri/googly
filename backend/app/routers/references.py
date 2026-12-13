from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user
from app.models import Reference, User, utcnow
from app.schemas import (
    ReferenceCreateRequest,
    ReferenceListOut,
    ReferenceOut,
    ReferencePromoteRequest,
    ReferencePromoteResponse,
    ReferenceUpdateRequest,
    serialize_kb_doc,
    serialize_reference,
)
from app.security import GooglyError, validate_reference_url
from app.services.kb_service import create_kb_document
from app.services.spaces_service import (
    build_space_column_condition,
    resolve_event_space_id,
    resolve_space_filter,
)

router = APIRouter(prefix="/api/v1/references", tags=["references"])


def infer_reference_type(url: str | None, explicit_type: str | None) -> str:
    if explicit_type:
        return explicit_type
    if not url:
        return "note"
    lower = url.strip().lower()
    if "docs.google.com/document" in lower:
        return "google_doc"
    if "drive.google.com" in lower:
        return "drive"
    return "url"


@router.get("", response_model=ReferenceListOut)
async def list_references(
    q: str | None = Query(default=None),
    ref_type: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    space_id: str | None = Query(default=None),
    include_chapter: bool = Query(default=True),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReferenceListOut:
    stmt = select(Reference).order_by(Reference.created_at.desc())
    if space_id is not None:
        mode, resolved_id = await resolve_space_filter(db, space_id)
        cond = build_space_column_condition(
            Reference.event_space_id, mode, resolved_id, include_chapter=include_chapter
        )
        if cond is not None:
            stmt = stmt.where(cond)
    if ref_type:
        stmt = stmt.where(Reference.ref_type == ref_type)
    res = await db.execute(stmt)
    refs = list(res.scalars().all())

    if tag:
        tag_l = tag.strip().lower()
        refs = [r for r in refs if any(t.lower() == tag_l for t in r.tags)]

    if q:
        q_l = q.strip().lower()
        refs = [
            r
            for r in refs
            if q_l in r.title.lower()
            or (r.url and q_l in r.url.lower())
            or q_l in r.summary.lower()
            or q_l in r.content_snippet.lower()
            or any(q_l in t.lower() for t in r.tags)
        ]

    items = [serialize_reference(r) for r in refs]
    return ReferenceListOut(items=items, total=len(items))


@router.get("/{ref_id}", response_model=ReferenceOut)
async def get_reference(
    ref_id: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReferenceOut:
    res = await db.execute(select(Reference).where(Reference.id == ref_id))
    ref = res.scalar_one_or_none()
    if ref is None:
        raise GooglyError(
            status_code=404,
            detail="Reference not found",
            code="REFERENCE_NOT_FOUND",
        )
    return serialize_reference(ref)


@router.post("", response_model=ReferenceOut, status_code=status.HTTP_201_CREATED)
async def create_reference(
    payload: ReferenceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReferenceOut:
    cleaned_url = (
        validate_reference_url(payload.url)
        if payload.url and payload.url.strip()
        else None
    )
    ref_type = infer_reference_type(cleaned_url, payload.ref_type)
    resolved_space_id = await resolve_event_space_id(db, payload.event_space_id)

    ref = Reference(
        title=payload.title.strip(),
        url=cleaned_url,
        ref_type=ref_type,
        summary=payload.summary.strip(),
        content_snippet=payload.content_snippet.strip(),
        event_space_id=resolved_space_id,
        created_by_id=current_user.id,
        created_at=utcnow(),
    )
    ref.tags = payload.tags
    db.add(ref)
    await db.commit()
    await db.refresh(ref)
    return serialize_reference(ref)


@router.patch("/{ref_id}", response_model=ReferenceOut)
async def update_reference(
    ref_id: str,
    payload: ReferenceUpdateRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReferenceOut:
    res = await db.execute(select(Reference).where(Reference.id == ref_id))
    ref = res.scalar_one_or_none()
    if ref is None:
        raise GooglyError(
            status_code=404,
            detail="Reference not found",
            code="REFERENCE_NOT_FOUND",
        )
    if payload.title is not None:
        ref.title = payload.title.strip()
    if payload.url is not None:
        raw_url = payload.url.strip()
        ref.url = validate_reference_url(raw_url) if raw_url else None
    if payload.ref_type is not None:
        ref.ref_type = payload.ref_type
    if payload.summary is not None:
        ref.summary = payload.summary.strip()
    if payload.content_snippet is not None:
        ref.content_snippet = payload.content_snippet.strip()
    if payload.tags is not None:
        ref.tags = payload.tags
    if "event_space_id" in payload.model_fields_set:
        ref.event_space_id = await resolve_event_space_id(db, payload.event_space_id)

    await db.commit()
    await db.refresh(ref)
    return serialize_reference(ref)


@router.delete("/{ref_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_reference(
    ref_id: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    res = await db.execute(select(Reference).where(Reference.id == ref_id))
    ref = res.scalar_one_or_none()
    if ref is None:
        raise GooglyError(
            status_code=404,
            detail="Reference not found",
            code="REFERENCE_NOT_FOUND",
        )
    await db.delete(ref)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{ref_id}/promote",
    response_model=ReferencePromoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def promote_reference_to_kb(
    ref_id: str,
    payload: ReferencePromoteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReferencePromoteResponse:
    res = await db.execute(select(Reference).where(Reference.id == ref_id))
    ref = res.scalar_one_or_none()
    if ref is None:
        raise GooglyError(
            status_code=404,
            detail="Reference not found",
            code="REFERENCE_NOT_FOUND",
        )

    doc_title = (payload.title or ref.title).strip()
    lines = [f"# {doc_title}", ""]
    if ref.url:
        lines.append(f"**Source URL:** {ref.url}")
        lines.append("")
    if ref.summary:
        lines.append("## Summary")
        lines.append(ref.summary)
        lines.append("")
    if ref.content_snippet:
        lines.append("## Notes & Excerpt")
        lines.append(ref.content_snippet)
        lines.append("")
    content_md = "\n".join(lines).strip() + "\n"

    target_space_id = (
        payload.event_space_id
        if "event_space_id" in payload.model_fields_set
        else ref.event_space_id
    )
    doc = await create_kb_document(
        db,
        user=current_user,
        title=doc_title,
        slug=payload.slug,
        category=payload.category,
        evidence_tag=payload.evidence_tag,
        status="published" if current_user.is_admin else "pending_review",
        content_md=content_md,
        tags=payload.tags if payload.tags is not None else ref.tags,
        source_path=ref.url or f"reference:{ref.id}",
        event_space_id=target_space_id,
        change_note=f"Promoted from reference '{ref.title}'",
    )

    ref.promoted_kb_id = doc.id
    await db.commit()
    await db.refresh(ref)

    return ReferencePromoteResponse(
        reference=serialize_reference(ref),
        kb_document=serialize_kb_doc(doc),
    )
