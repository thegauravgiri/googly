from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user, require_admin
from app.models import KbRevision, User
from app.schemas import (
    KbApproveRequest,
    KbCreateRequest,
    KbDocOut,
    KbListOut,
    KbReindexEmbeddingsOut,
    KbReindexEmbeddingsRequest,
    KbRejectRequest,
    KbRevisionListOut,
    KbUpdateRequest,
    serialize_kb_doc,
    serialize_kb_revision,
)
from app.security import GooglyError
from app.services.embeddings import reindex_missing_embeddings
from app.services.kb_service import (
    approve_kb_document,
    create_kb_document,
    get_kb_doc_by_id_or_slug,
    reject_kb_document,
    search_kb_documents,
    update_kb_document,
)

router = APIRouter(prefix="/api/v1/kb", tags=["kb"])


@router.get("", response_model=KbListOut)
async def list_kb_documents(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    evidence_tag: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    tag: str | None = Query(default=None),
    space_id: str | None = Query(default=None),
    include_chapter: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbListOut:
    search_meta: dict[str, str | None] = {}
    hits, pending_count = await search_kb_documents(
        db,
        q=q,
        category=category,
        evidence_tag=evidence_tag,
        status=status_filter,
        tag=tag,
        space_id=space_id,
        include_chapter=include_chapter,
        include_pending=True,
        user=current_user,
        search_meta=search_meta,
    )
    items = [serialize_kb_doc(h.document) for h in hits]
    mode = "hybrid" if search_meta.get("search_mode") == "hybrid" else "lexical"
    return KbListOut(
        items=items,
        total=len(items),
        pending_review_count=pending_count,
        search_mode=mode,
    )


@router.post("/reindex-embeddings", response_model=KbReindexEmbeddingsOut)
async def reindex_kb_embeddings_endpoint(
    force: bool = Query(default=False),
    space_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    payload: KbReindexEmbeddingsRequest | None = Body(default=None),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> KbReindexEmbeddingsOut:
    effective_force = bool(force or (payload.force if payload is not None else False))
    effective_space_id = (
        payload.space_id if payload is not None and payload.space_id is not None else space_id
    )
    effective_limit = (
        payload.limit if payload is not None and payload.limit is not None else limit
    )
    summary = await reindex_missing_embeddings(
        db,
        user=admin,
        force=effective_force,
        limit=effective_limit,
        space_id=effective_space_id,
    )
    return KbReindexEmbeddingsOut(**summary)


@router.get("/{id_or_slug}", response_model=KbDocOut)
async def get_kb_document(
    id_or_slug: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    doc = await get_kb_doc_by_id_or_slug(db, id_or_slug)
    if doc is None:
        raise GooglyError(
            status_code=404,
            detail=f"Knowledge Base document '{id_or_slug}' not found",
            code="KB_DOC_NOT_FOUND",
        )
    return serialize_kb_doc(doc)


@router.post("", response_model=KbDocOut, status_code=status.HTTP_201_CREATED)
async def create_kb_doc_endpoint(
    payload: KbCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    doc = await create_kb_document(
        db,
        user=current_user,
        title=payload.title,
        slug=payload.slug,
        category=payload.category,
        evidence_tag=payload.evidence_tag,
        status=payload.status,
        content_md=payload.content_md,
        tags=payload.tags,
        source_path=payload.source_path,
        google_doc_id=payload.google_doc_id,
        event_space_id=payload.event_space_id,
        change_note=payload.change_note,
    )
    return serialize_kb_doc(doc)


@router.patch("/{id_or_slug}", response_model=KbDocOut)
async def update_kb_doc_endpoint(
    id_or_slug: str,
    payload: KbUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    doc = await get_kb_doc_by_id_or_slug(db, id_or_slug)
    if doc is None:
        raise GooglyError(
            status_code=404,
            detail=f"Knowledge Base document '{id_or_slug}' not found",
            code="KB_DOC_NOT_FOUND",
        )
    updated = await update_kb_document(
        db,
        doc=doc,
        user=current_user,
        title=payload.title,
        category=payload.category,
        evidence_tag=payload.evidence_tag,
        status=payload.status,
        content_md=payload.content_md,
        tags=payload.tags,
        source_path=payload.source_path,
        event_space_id=payload.event_space_id,
        update_space="event_space_id" in payload.model_fields_set,
        change_note=payload.change_note,
    )
    return serialize_kb_doc(updated)


@router.post("/{id_or_slug}/approve", response_model=KbDocOut)
async def approve_kb_doc_endpoint(
    id_or_slug: str,
    payload: KbApproveRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    doc = await get_kb_doc_by_id_or_slug(db, id_or_slug)
    if doc is None:
        raise GooglyError(
            status_code=404,
            detail=f"Knowledge Base document '{id_or_slug}' not found",
            code="KB_DOC_NOT_FOUND",
        )
    approved = await approve_kb_document(
        db,
        doc=doc,
        admin_user=admin,
        evidence_tag=payload.evidence_tag,
        change_note=payload.change_note,
    )
    return serialize_kb_doc(approved)


@router.post("/{id_or_slug}/reject", response_model=KbDocOut)
async def reject_kb_doc_endpoint(
    id_or_slug: str,
    payload: KbRejectRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    doc = await get_kb_doc_by_id_or_slug(db, id_or_slug)
    if doc is None:
        raise GooglyError(
            status_code=404,
            detail=f"Knowledge Base document '{id_or_slug}' not found",
            code="KB_DOC_NOT_FOUND",
        )
    rejected = await reject_kb_document(
        db,
        doc=doc,
        admin_user=admin,
        change_note=payload.change_note,
        archive=payload.archive,
    )
    return serialize_kb_doc(rejected)


@router.get("/{id_or_slug}/revisions", response_model=KbRevisionListOut)
async def list_kb_revisions(
    id_or_slug: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbRevisionListOut:
    doc = await get_kb_doc_by_id_or_slug(db, id_or_slug)
    if doc is None:
        raise GooglyError(
            status_code=404,
            detail=f"Knowledge Base document '{id_or_slug}' not found",
            code="KB_DOC_NOT_FOUND",
        )
    res = await db.execute(
        select(KbRevision)
        .where(KbRevision.doc_id == doc.id)
        .order_by(KbRevision.version.desc())
    )
    revs = list(res.scalars().all())

    editor_ids = {r.edited_by_id for r in revs if r.edited_by_id}
    editor_names: dict[str, str] = {}
    if editor_ids:
        users_res = await db.execute(select(User).where(User.id.in_(editor_ids)))
        for u in users_res.scalars().all():
            editor_names[u.id] = u.full_name

    items = [
        serialize_kb_revision(r, edited_by_name=editor_names.get(r.edited_by_id or ""))
        for r in revs
    ]
    return KbRevisionListOut(items=items, total=len(items))


@router.delete("/{id_or_slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_kb_doc_endpoint(
    id_or_slug: str,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    doc = await get_kb_doc_by_id_or_slug(db, id_or_slug)
    if doc is None:
        raise GooglyError(
            status_code=404,
            detail=f"Knowledge Base document '{id_or_slug}' not found",
            code="KB_DOC_NOT_FOUND",
        )
    await db.delete(doc)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
