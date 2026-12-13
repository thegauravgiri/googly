from __future__ import annotations

import re

from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import (
    GoogleAuthorizeRequest,
    GoogleAuthorizeResponse,
    GoogleDocAppendRequest,
    GoogleDocAppendResponse,
    GoogleDocExportRequest,
    GoogleDocExportResponse,
    GoogleDocImportRequest,
    GoogleLinkImportRequest,
    GoogleDocItem,
    GoogleDocUpdateRequest,
    GoogleDocUpdateResponse,
    GoogleDocsListOut,
    GoogleDocsSyncAllResponse,
    GooglePresentationCreateRequest,
    GooglePresentationCreateResponse,
    GooglePresentationImportRequest,
    GooglePresentationReadOut,
    GoogleSheetAppendRequest,
    GoogleSheetAppendResponse,
    GoogleSheetCreateRequest,
    GoogleSheetCreateResponse,
    GoogleSheetImportRequest,
    GoogleSheetReadOut,
    GoogleSheetUpdateValuesRequest,
    GoogleSheetUpdateValuesResponse,
    GoogleSlideAddRequest,
    GoogleSlideAddResponse,
    GoogleStatusOut,
    KbDocOut,
    ReferenceOut,
    serialize_kb_doc,
    serialize_reference,
)
from app.security import GooglyError
from app.services.google_docs import (
    add_slide_to_presentation,
    append_google_sheet_rows,
    append_text_to_google_doc,
    build_google_authorize_url,
    create_google_presentation,
    create_google_sheet,
    disconnect_google,
    export_markdown_to_google_doc,
    get_google_status,
    handle_google_oauth_callback,
    import_google_doc_to_kb,
    import_google_doc_to_reference,
    import_google_presentation_to_kb,
    import_google_sheet_to_kb,
    list_google_docs,
    list_google_sheets,
    list_google_slides,
    read_google_doc_markdown,
    read_google_presentation,
    read_google_sheet,
    sync_all_linked_google_docs,
    update_google_doc,
    update_google_sheet_values,
)
from app.services.kb_service import get_kb_doc_by_id_or_slug

router = APIRouter(prefix="/api/v1/integrations/google", tags=["google-integrations"])


@router.get("/status", response_model=GoogleStatusOut)
async def google_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleStatusOut:
    data = await get_google_status(db, current_user)
    return GoogleStatusOut(**data)


@router.post("/authorize", response_model=GoogleAuthorizeResponse)
async def google_authorize(
    payload: GoogleAuthorizeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleAuthorizeResponse:
    url = await build_google_authorize_url(
        db,
        current_user,
        include_vertex_scope=payload.include_vertex_scope,
        force_consent=payload.force_consent,
    )
    return GoogleAuthorizeResponse(authorize_url=url)


@router.get("/callback")
async def google_oauth_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    frontend = settings.frontend_base_url.rstrip("/")
    if error:
        qs = urlencode({"tab": "google", "google": "error", "error": error})
        return RedirectResponse(url=f"{frontend}/integrations?{qs}", status_code=302)
    if not code or not state:
        qs = urlencode({"tab": "google", "google": "error", "error": "missing_code_or_state"})
        return RedirectResponse(url=f"{frontend}/integrations?{qs}", status_code=302)

    try:
        await handle_google_oauth_callback(db, code=code, state=state)
    except GooglyError as exc:
        qs = urlencode({"tab": "google", "google": "error", "error": exc.code or "oauth_failed"})
        return RedirectResponse(url=f"{frontend}/integrations?{qs}", status_code=302)

    return RedirectResponse(
        url=f"{frontend}/integrations?tab=google&connected=1&google=connected",
        status_code=302,
    )


@router.delete("/disconnect", status_code=status.HTTP_204_NO_CONTENT)
async def google_disconnect(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    await disconnect_google(db, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


_LINK_RE = re.compile(
    r"docs\.google\.com/(document|spreadsheets|presentation)/d/([A-Za-z0-9_-]{10,})"
)


@router.post(
    "/import-link",
    response_model=KbDocOut,
    status_code=status.HTTP_201_CREATED,
)
async def google_import_link(
    payload: GoogleLinkImportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    """Import a Google Doc/Sheet/Slides deck into the KB from a pasted share link."""
    m = _LINK_RE.search(payload.url.strip())
    if m is None:
        raise GooglyError(
            status_code=422,
            detail="That doesn't look like a Google Docs, Sheets or Slides link.",
            code="INVALID_GOOGLE_LINK",
        )
    kind, file_id = m.group(1), m.group(2)
    tags = payload.tags or []
    common = dict(tags=tags, event_space_id=payload.event_space_id)
    if kind == "document":
        doc = await import_google_doc_to_kb(db, current_user, file_id, **common)
    elif kind == "spreadsheets":
        doc = await import_google_sheet_to_kb(db, current_user, file_id, **common)
    else:
        doc = await import_google_presentation_to_kb(db, current_user, file_id, **common)
    return serialize_kb_doc(doc)


@router.get("/docs", response_model=GoogleDocsListOut)
async def google_list_docs(
    q: str | None = Query(default=None),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleDocsListOut:
    items = await list_google_docs(db, current_user, q=q, page_size=page_size)
    return GoogleDocsListOut(
        items=[GoogleDocItem(**it) for it in items],
        total=len(items),
    )


@router.get("/docs/{file_id}")
async def google_read_doc(
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    return await read_google_doc_markdown(db, current_user, file_id)


@router.post(
    "/docs/{file_id}/import",
    response_model=KbDocOut,
    status_code=status.HTTP_201_CREATED,
)
async def google_import_doc_to_kb(
    file_id: str,
    payload: GoogleDocImportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    doc = await import_google_doc_to_kb(
        db,
        current_user,
        file_id,
        category=payload.category,
        evidence_tag=payload.evidence_tag,
        tags=payload.tags,
        event_space_id=payload.event_space_id,
    )
    return serialize_kb_doc(doc)


@router.post(
    "/docs/{file_id}/import-reference",
    response_model=ReferenceOut,
    status_code=status.HTTP_201_CREATED,
)
async def google_import_doc_to_reference(
    file_id: str,
    payload: GoogleDocImportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReferenceOut:
    ref = await import_google_doc_to_reference(
        db,
        current_user,
        file_id,
        tags=payload.tags,
        event_space_id=payload.event_space_id,
    )
    return serialize_reference(ref)


@router.post(
    "/docs/export",
    response_model=GoogleDocExportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def google_export_doc(
    payload: GoogleDocExportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleDocExportResponse:
    title = payload.title
    content_md = payload.content_md
    kb_doc_id = payload.kb_doc_id

    if kb_doc_id:
        kb_doc = await get_kb_doc_by_id_or_slug(db, kb_doc_id)
        if kb_doc is None:
            raise GooglyError(status_code=404, detail="KB document not found", code="KB_NOT_FOUND")
        kb_doc_id = kb_doc.id
        title = title or kb_doc.title
        content_md = content_md if content_md is not None else kb_doc.content_md

    if not title or content_md is None:
        raise GooglyError(
            status_code=422,
            detail="Provide either 'kb_doc_id' or both 'title' and 'content_md'.",
            code="INVALID_EXPORT_REQUEST",
        )

    res = await export_markdown_to_google_doc(
        db,
        current_user,
        title=title,
        content_md=content_md,
        kb_doc_id=kb_doc_id,
        folder_id=payload.folder_id,
    )
    return GoogleDocExportResponse(**res)


@router.post("/docs/{file_id}/append", response_model=GoogleDocAppendResponse)
async def google_append_doc(
    file_id: str,
    payload: GoogleDocAppendRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleDocAppendResponse:
    res = await append_text_to_google_doc(db, current_user, file_id, payload.text)
    return GoogleDocAppendResponse(**res)


@router.post("/docs/sync-all", response_model=GoogleDocsSyncAllResponse)
async def google_sync_all_docs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleDocsSyncAllResponse:
    res = await sync_all_linked_google_docs(db, current_user)
    return GoogleDocsSyncAllResponse(**res)


@router.post("/docs/{file_id}/update", response_model=GoogleDocUpdateResponse)
async def google_update_doc(
    file_id: str,
    payload: GoogleDocUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleDocUpdateResponse:
    res = await update_google_doc(
        db,
        current_user,
        file_id,
        content_text=payload.content_text,
        replace_text=payload.replace_text,
        with_text=payload.with_text,
        match_case=payload.match_case,
    )
    return GoogleDocUpdateResponse(**res)


# --- Google Sheets ---


@router.get("/sheets", response_model=GoogleDocsListOut)
async def google_list_sheets(
    q: str | None = Query(default=None),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleDocsListOut:
    items = await list_google_sheets(db, current_user, q=q, page_size=page_size)
    return GoogleDocsListOut(
        items=[GoogleDocItem(**it) for it in items],
        total=len(items),
    )


@router.get("/sheets/{spreadsheet_id}", response_model=GoogleSheetReadOut)
async def google_read_sheet(
    spreadsheet_id: str,
    range_a1: str | None = Query(default=None, alias="range"),
    range_a1_alt: str | None = Query(default=None, alias="range_a1"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleSheetReadOut:
    effective_range = range_a1_alt or range_a1
    data = await read_google_sheet(db, current_user, spreadsheet_id, range_a1=effective_range)
    return GoogleSheetReadOut(**data)


@router.post(
    "/sheets",
    response_model=GoogleSheetCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def google_create_sheet(
    payload: GoogleSheetCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleSheetCreateResponse:
    res = await create_google_sheet(
        db,
        current_user,
        title=payload.title,
        headers=payload.headers,
        rows=payload.rows,
        sheet_title=payload.sheet_title,
    )
    return GoogleSheetCreateResponse(**res)


@router.post("/sheets/{spreadsheet_id}/append", response_model=GoogleSheetAppendResponse)
async def google_append_sheet(
    spreadsheet_id: str,
    payload: GoogleSheetAppendRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleSheetAppendResponse:
    res = await append_google_sheet_rows(
        db,
        current_user,
        spreadsheet_id,
        range_a1=payload.range_a1,
        rows=payload.rows,
    )
    return GoogleSheetAppendResponse(**res)


@router.put("/sheets/{spreadsheet_id}/values", response_model=GoogleSheetUpdateValuesResponse)
async def google_update_sheet_values(
    spreadsheet_id: str,
    payload: GoogleSheetUpdateValuesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleSheetUpdateValuesResponse:
    res = await update_google_sheet_values(
        db,
        current_user,
        spreadsheet_id,
        range_a1=payload.range_a1,
        values=payload.values,
    )
    return GoogleSheetUpdateValuesResponse(**res)


@router.post(
    "/sheets/{spreadsheet_id}/import",
    response_model=KbDocOut,
    status_code=status.HTTP_201_CREATED,
)
async def google_import_sheet_to_kb(
    spreadsheet_id: str,
    payload: GoogleSheetImportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    doc = await import_google_sheet_to_kb(
        db,
        current_user,
        spreadsheet_id,
        range_a1=payload.range_a1,
        category=payload.category,
        evidence_tag=payload.evidence_tag,
        tags=payload.tags,
        event_space_id=payload.event_space_id,
    )
    return serialize_kb_doc(doc)


# --- Google Slides ---


@router.get("/slides", response_model=GoogleDocsListOut)
async def google_list_slides(
    q: str | None = Query(default=None),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleDocsListOut:
    items = await list_google_slides(db, current_user, q=q, page_size=page_size)
    return GoogleDocsListOut(
        items=[GoogleDocItem(**it) for it in items],
        total=len(items),
    )


@router.get("/slides/{presentation_id}", response_model=GooglePresentationReadOut)
async def google_read_presentation(
    presentation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GooglePresentationReadOut:
    data = await read_google_presentation(db, current_user, presentation_id)
    return GooglePresentationReadOut(**data)


@router.post(
    "/slides",
    response_model=GooglePresentationCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def google_create_presentation(
    payload: GooglePresentationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GooglePresentationCreateResponse:
    slides_dicts = [s.model_dump() for s in payload.slides] if payload.slides else None
    res = await create_google_presentation(
        db,
        current_user,
        title=payload.title,
        slides=slides_dicts,
    )
    return GooglePresentationCreateResponse(**res)


@router.post(
    "/slides/{presentation_id}/slides",
    response_model=GoogleSlideAddResponse,
    status_code=status.HTTP_201_CREATED,
)
async def google_add_slide(
    presentation_id: str,
    payload: GoogleSlideAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GoogleSlideAddResponse:
    res = await add_slide_to_presentation(
        db,
        current_user,
        presentation_id,
        title=payload.title,
        body=payload.body,
        speaker_notes=payload.speaker_notes,
    )
    return GoogleSlideAddResponse(**res)


@router.post(
    "/slides/{presentation_id}/import",
    response_model=KbDocOut,
    status_code=status.HTTP_201_CREATED,
)
async def google_import_presentation_to_kb(
    presentation_id: str,
    payload: GooglePresentationImportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    doc = await import_google_presentation_to_kb(
        db,
        current_user,
        presentation_id,
        category=payload.category,
        evidence_tag=payload.evidence_tag,
        tags=payload.tags,
        event_space_id=payload.event_space_id,
    )
    return serialize_kb_doc(doc)
