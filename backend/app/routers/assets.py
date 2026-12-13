from __future__ import annotations

import base64
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user, get_optional_user
from app.models import Chat, ChatArtifact, ChatAsset, ChatCollaborator, User, ensure_utc
from app.schemas import (
    ChatArtifactListOut,
    ChatArtifactOut,
    ChatAssetDataUrlOut,
    ChatAssetListOut,
    ChatAssetOut,
)
from app.security import GooglyError
from app.services.assets_service import decode_data_url_image, save_asset
from app.services.spaces_service import (
    build_space_column_condition,
    resolve_event_space_id,
    resolve_space_filter,
)

router = APIRouter(tags=["assets"])


async def _compute_chat_access(
    db: AsyncSession, chat: Chat, user: User | None
) -> tuple[bool, bool]:
    if user is None:
        return (chat.share_mode == "link_view", False)
    if chat.owner_id == user.id:
        return (True, True)
    res = await db.execute(
        select(ChatCollaborator).where(
            ChatCollaborator.chat_id == chat.id,
            ChatCollaborator.user_id == user.id,
        )
    )
    collab = res.scalar_one_or_none()
    if collab is not None:
        return (True, collab.permission == "edit")
    if chat.share_mode == "workspace_collab":
        return (True, True)
    if chat.share_mode in ("workspace_view", "link_view"):
        return (True, False)
    return (False, False)


def _to_asset_out(asset: ChatAsset) -> ChatAssetOut:
    return ChatAssetOut(
        id=asset.id,
        chat_id=asset.chat_id,
        owner_id=asset.owner_id,
        event_space_id=asset.event_space_id,
        filename=asset.filename,
        mime_type=asset.mime_type,
        source=asset.source,
        prompt=asset.prompt,
        width=asset.width,
        height=asset.height,
        size_bytes=asset.size_bytes,
        url=f"/api/v1/assets/{asset.id}",
        created_at=ensure_utc(asset.created_at),
    )


def _to_artifact_out(artifact: ChatArtifact) -> ChatArtifactOut:
    return ChatArtifactOut(
        id=artifact.id,
        chat_id=artifact.chat_id,
        message_id=artifact.message_id,
        owner_id=artifact.owner_id,
        title=artifact.title,
        artifact_type=artifact.artifact_type,
        width=artifact.width,
        height=artifact.height,
        html_code=artifact.html_code,
        asset_ids=artifact.asset_ids,
        version=artifact.version,
        created_at=ensure_utc(artifact.created_at),
    )


@router.post(
    "/api/v1/assets",
    response_model=ChatAssetOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_asset(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatAssetOut:
    """Upload an image via multipart/form-data or paste via application/json data_url."""
    content_type = (request.headers.get("content-type") or "").lower()

    raw_bytes: bytes
    filename: str | None = None
    chat_id: str | None = None
    event_space_id: str | None = None
    source: str = "upload"

    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            raise GooglyError(
                status_code=422,
                detail="Missing 'file' field in multipart/form-data upload",
                code="MISSING_FILE",
            )
        raw_bytes = await upload.read()
        filename = getattr(upload, "filename", None) or "upload.png"
        raw_chat_id = form.get("chat_id")
        chat_id = str(raw_chat_id).strip() if raw_chat_id and str(raw_chat_id).strip() else None
        raw_space_id = form.get("event_space_id")
        event_space_id = (
            str(raw_space_id).strip() if raw_space_id and str(raw_space_id).strip() else None
        )
        raw_source = form.get("source")
        source = str(raw_source).strip() if raw_source and str(raw_source).strip() else "upload"
    elif "application/json" in content_type:
        try:
            body: Any = await request.json()
        except Exception as exc:
            raise GooglyError(
                status_code=422,
                detail=f"Invalid JSON payload: {exc}",
                code="INVALID_JSON",
            ) from exc
        if not isinstance(body, dict) or not body.get("data_url"):
            raise GooglyError(
                status_code=422,
                detail="JSON payload must include 'data_url'",
                code="MISSING_DATA_URL",
            )
        raw_bytes = decode_data_url_image(str(body.get("data_url") or ""))
        filename = str(body.get("filename") or "pasted-image.png").strip() or "pasted-image.png"
        raw_chat_id = body.get("chat_id")
        chat_id = str(raw_chat_id).strip() if raw_chat_id and str(raw_chat_id).strip() else None
        raw_space_id = body.get("event_space_id")
        event_space_id = (
            str(raw_space_id).strip() if raw_space_id and str(raw_space_id).strip() else None
        )
        raw_source = body.get("source")
        source = str(raw_source).strip() if raw_source and str(raw_source).strip() else "paste"
    else:
        raise GooglyError(
            status_code=415,
            detail="Content-Type must be multipart/form-data or application/json",
            code="UNSUPPORTED_MEDIA_TYPE",
        )

    chat_space_id: str | None = None
    if chat_id is not None:
        chat_res = await db.execute(select(Chat).where(Chat.id == chat_id))
        chat = chat_res.scalar_one_or_none()
        if chat is None:
            raise GooglyError(status_code=404, detail="Chat not found", code="CHAT_NOT_FOUND")
        _, can_edit = await _compute_chat_access(db, chat, current_user)
        if not can_edit:
            raise GooglyError(
                status_code=403,
                detail="You do not have permission to attach assets to this chat",
                code="FORBIDDEN",
            )
        chat_space_id = chat.event_space_id

    resolved_space_id = (
        await resolve_event_space_id(db, event_space_id)
        if event_space_id is not None
        else chat_space_id
    )

    asset = await save_asset(
        db,
        user=current_user,
        raw_bytes=raw_bytes,
        filename=filename,
        source=source,
        chat_id=chat_id,
        event_space_id=resolved_space_id,
    )
    return _to_asset_out(asset)


@router.get("/api/v1/assets", response_model=ChatAssetListOut)
async def list_assets(
    chat_id: str | None = Query(default=None),
    space_id: str | None = Query(default=None),
    include_chapter: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatAssetListOut:
    """List assets scoped to a chat or the user's/workspace's recent assets (no base64 payload)."""
    space_cond = None
    if space_id is not None:
        mode, resolved_id = await resolve_space_filter(db, space_id)
        space_cond = build_space_column_condition(
            ChatAsset.event_space_id, mode, resolved_id, include_chapter=include_chapter
        )

    if chat_id:
        chat_res = await db.execute(select(Chat).where(Chat.id == chat_id))
        chat = chat_res.scalar_one_or_none()
        if chat is None:
            raise GooglyError(status_code=404, detail="Chat not found", code="CHAT_NOT_FOUND")
        can_view, _ = await _compute_chat_access(db, chat, current_user)
        if not can_view:
            raise GooglyError(status_code=403, detail="Access denied to this chat", code="FORBIDDEN")
        stmt = select(ChatAsset).where(ChatAsset.chat_id == chat_id)
        if space_cond is not None:
            stmt = stmt.where(space_cond)
        res = await db.execute(stmt.order_by(ChatAsset.created_at.desc()).limit(limit))
        assets = list(res.scalars().all())
    else:
        # Return user's own assets plus assets in workspace-visible chats
        collab_res = await db.execute(
            select(ChatCollaborator.chat_id).where(ChatCollaborator.user_id == current_user.id)
        )
        collab_chat_ids = [cid for (cid,) in collab_res.all()]

        visible_chats_res = await db.execute(
            select(Chat.id).where(
                or_(
                    Chat.owner_id == current_user.id,
                    Chat.share_mode.in_(("workspace_view", "workspace_collab")),
                    Chat.id.in_(collab_chat_ids) if collab_chat_ids else False,
                )
            )
        )
        visible_chat_ids = [cid for (cid,) in visible_chats_res.all()]

        stmt = select(ChatAsset).where(
            or_(
                ChatAsset.owner_id == current_user.id,
                ChatAsset.chat_id.in_(visible_chat_ids) if visible_chat_ids else False,
            )
        )
        if space_cond is not None:
            stmt = stmt.where(space_cond)
        res = await db.execute(stmt.order_by(ChatAsset.created_at.desc()).limit(limit))
        assets = list(res.scalars().all())

    items = [_to_asset_out(a) for a in assets]
    return ChatAssetListOut(items=items, total=len(items))


@router.get("/api/v1/assets/{asset_id}")
async def get_asset_binary(
    asset_id: str,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Serve raw image binary for <img> tags & sandboxed artifact iframes (UUID capability URL)."""
    res = await db.execute(select(ChatAsset).where(ChatAsset.id == asset_id))
    asset = res.scalar_one_or_none()
    if asset is None or not asset.data_b64:
        raise GooglyError(status_code=404, detail="Asset not found", code="ASSET_NOT_FOUND")
    try:
        raw_bytes = base64.b64decode(asset.data_b64)
    except Exception as exc:
        raise GooglyError(
            status_code=500,
            detail=f"Stored asset payload is corrupted: {exc}",
            code="ASSET_CORRUPTED",
        ) from exc
    return Response(
        content=raw_bytes,
        media_type=asset.mime_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/api/v1/assets/{asset_id}/data-url", response_model=ChatAssetDataUrlOut)
async def get_asset_data_url(
    asset_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatAssetDataUrlOut:
    """Return base64 data URL so sandboxed preview iframes can inline assets with zero CORS taint."""
    res = await db.execute(select(ChatAsset).where(ChatAsset.id == asset_id))
    asset = res.scalar_one_or_none()
    if asset is None or not asset.data_b64:
        raise GooglyError(status_code=404, detail="Asset not found", code="ASSET_NOT_FOUND")
    if asset.chat_id:
        chat_res = await db.execute(select(Chat).where(Chat.id == asset.chat_id))
        chat = chat_res.scalar_one_or_none()
        if chat is not None:
            can_view, _ = await _compute_chat_access(db, chat, current_user)
            if not can_view and asset.owner_id != current_user.id and not current_user.is_admin:
                raise GooglyError(status_code=403, detail="Access denied to this asset", code="FORBIDDEN")
    elif asset.owner_id and asset.owner_id != current_user.id and not current_user.is_admin:
        raise GooglyError(status_code=403, detail="Access denied to this asset", code="FORBIDDEN")

    return ChatAssetDataUrlOut(
        id=asset.id,
        mime_type=asset.mime_type,
        data_url=f"data:{asset.mime_type};base64,{asset.data_b64}",
    )


@router.delete("/api/v1/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete an asset (owner or workspace admin only)."""
    res = await db.execute(select(ChatAsset).where(ChatAsset.id == asset_id))
    asset = res.scalar_one_or_none()
    if asset is None:
        raise GooglyError(status_code=404, detail="Asset not found", code="ASSET_NOT_FOUND")
    if asset.owner_id != current_user.id and not current_user.is_admin:
        raise GooglyError(
            status_code=403,
            detail="Only the asset owner or a workspace admin can delete this asset",
            code="FORBIDDEN",
        )
    await db.delete(asset)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api/v1/chats/{chat_id}/artifacts", response_model=ChatArtifactListOut)
async def list_chat_artifacts(
    chat_id: str,
    optional_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> ChatArtifactListOut:
    """List all HTML/CSS artifacts in a chat, ordered by version ascending."""
    chat_res = await db.execute(select(Chat).where(Chat.id == chat_id))
    chat = chat_res.scalar_one_or_none()
    if chat is None:
        raise GooglyError(status_code=404, detail="Chat not found", code="CHAT_NOT_FOUND")
    can_view, _ = await _compute_chat_access(db, chat, optional_user)
    if not can_view:
        if optional_user is None:
            raise GooglyError(status_code=401, detail="Authentication required", code="AUTH_REQUIRED")
        raise GooglyError(status_code=403, detail="Access denied to this chat", code="FORBIDDEN")

    res = await db.execute(
        select(ChatArtifact)
        .where(ChatArtifact.chat_id == chat.id)
        .order_by(ChatArtifact.version.asc(), ChatArtifact.created_at.asc())
    )
    items = [_to_artifact_out(a) for a in res.scalars().all()]
    return ChatArtifactListOut(items=items, total=len(items))


@router.get("/api/v1/artifacts/{artifact_id}", response_model=ChatArtifactOut)
async def get_artifact(
    artifact_id: str,
    optional_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> ChatArtifactOut:
    """Retrieve a single HTML/CSS artifact by ID."""
    res = await db.execute(select(ChatArtifact).where(ChatArtifact.id == artifact_id))
    artifact = res.scalar_one_or_none()
    if artifact is None:
        raise GooglyError(status_code=404, detail="Artifact not found", code="ARTIFACT_NOT_FOUND")

    chat_res = await db.execute(select(Chat).where(Chat.id == artifact.chat_id))
    chat = chat_res.scalar_one_or_none()
    if chat is not None:
        can_view, _ = await _compute_chat_access(db, chat, optional_user)
        if not can_view:
            if optional_user is None:
                raise GooglyError(status_code=401, detail="Authentication required", code="AUTH_REQUIRED")
            raise GooglyError(status_code=403, detail="Access denied to this artifact", code="FORBIDDEN")

    return _to_artifact_out(artifact)
