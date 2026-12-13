from __future__ import annotations

import secrets
from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic import Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import get_current_user, get_optional_user
from app.models import (
    Chat,
    ChatCollaborator,
    Memory,
    Message,
    User,
    ensure_utc,
    utcnow,
)
from app.schemas import (
    ChatCreateRequest,
    ChatDetailOut,
    ChatListOut,
    ChatOut,
    ChatShareRequest,
    ChatShareResponse,
    ChatStreamRequest,
    ChatUpdateRequest,
    CollaboratorAddRequest,
    CollaboratorOut,
    EvidenceTagLiteral,
    GooglyBaseModel,
    KbDocOut,
    MemoryOut,
    MemoryScopeLiteral,
    MessageOut,
    serialize_kb_doc,
    serialize_memory,
)
from app.security import GooglyError, validate_gemini_model
from app.services.agent_orchestrator import stream_chat_turn
from app.services.ai_provider import get_workspace_settings
from app.services.kb_service import create_kb_document, slugify
from app.services.spaces_service import (
    build_space_column_condition,
    resolve_event_space_id,
    resolve_space_filter,
)

router = APIRouter(tags=["chats"])


class MessagePromoteKbRequest(GooglyBaseModel):
    title: str | None = Field(default=None, max_length=255)
    slug: str | None = Field(default=None, max_length=160)
    category: str = "Event Operations"
    evidence_tag: EvidenceTagLiteral = "draft"
    tags: list[str] = Field(default_factory=list)


class MessageSaveMemoryRequest(GooglyBaseModel):
    scope: MemoryScopeLiteral = "user"
    category: str = "general"
    content: str | None = None
    pinned: bool = False


class ChatShareExtendedRequest(ChatShareRequest):
    collaborators: list[CollaboratorAddRequest] | None = None


def _generate_share_slug(title: str) -> str:
    base = slugify(title or "chat", max_length=32)
    suffix = secrets.token_hex(3)
    return f"{base}-{suffix}"


async def _get_chat_or_404(db: AsyncSession, chat_id: str) -> Chat:
    res = await db.execute(select(Chat).where(Chat.id == chat_id))
    chat = res.scalar_one_or_none()
    if chat is None:
        raise GooglyError(status_code=404, detail="Chat not found", code="CHAT_NOT_FOUND")
    return chat


async def _get_collaborator(
    db: AsyncSession, chat_id: str, user_id: str
) -> ChatCollaborator | None:
    res = await db.execute(
        select(ChatCollaborator).where(
            ChatCollaborator.chat_id == chat_id,
            ChatCollaborator.user_id == user_id,
        )
    )
    return res.scalar_one_or_none()


async def _compute_access(
    db: AsyncSession, chat: Chat, user: User | None
) -> tuple[bool, bool]:
    """Return (can_view, can_edit) for a given chat and optional user.

    Strict privacy & share-mode guarantees:
    - Private chats are accessible ONLY to the owner and explicitly invited collaborators
      (never readable or mutable by other users, including admins).
    - `workspace_view` and `link_view` chats are read-only for non-collaborators
      (only owner or explicit `edit` collaborators may mutate or stream messages).
    """
    if user is None:
        return (chat.share_mode == "link_view", False)

    if chat.owner_id == user.id:
        return (True, True)

    collab = await _get_collaborator(db, chat.id, user.id)
    if collab is not None:
        return (True, collab.permission == "edit")

    if chat.share_mode == "workspace_collab":
        return (True, True)
    if chat.share_mode in ("workspace_view", "link_view"):
        return (True, False)
    return (False, False)


def _can_manage_chat(chat: Chat, user: User) -> bool:
    """Owner may always manage their chat; admins may moderate non-private shared chats."""
    if chat.owner_id == user.id:
        return True
    return bool(user.is_admin and chat.share_mode != "private")


async def _serialize_chat_out(
    db: AsyncSession,
    chat: Chat,
    *,
    user: User | None,
    owner_name: str | None = None,
    collaborator_count: int | None = None,
    can_edit: bool | None = None,
) -> ChatOut:
    if owner_name is None:
        u_res = await db.execute(select(User.full_name).where(User.id == chat.owner_id))
        owner_name = u_res.scalar_one_or_none() or "Organizer"
    if collaborator_count is None:
        cnt_res = await db.execute(
            select(func.count(ChatCollaborator.id)).where(ChatCollaborator.chat_id == chat.id)
        )
        collaborator_count = int(cnt_res.scalar() or 0)
    if can_edit is None:
        _, can_edit = await _compute_access(db, chat, user)

    return ChatOut(
        id=chat.id,
        title=chat.title,
        owner_id=chat.owner_id,
        owner_name=owner_name,
        model=chat.model,
        active_skill_ids=chat.active_skill_ids,
        active_mcp_ids=chat.active_mcp_ids,
        share_mode=chat.share_mode,
        share_slug=chat.share_slug,
        event_space_id=chat.event_space_id,
        collaborator_count=collaborator_count,
        can_edit=can_edit,
        created_at=ensure_utc(chat.created_at),
        updated_at=ensure_utc(chat.updated_at),
    )


async def _serialize_chat_detail(
    db: AsyncSession,
    chat: Chat,
    *,
    user: User | None,
) -> ChatDetailOut:
    _, can_edit = await _compute_access(db, chat, user)

    c_res = await db.execute(
        select(ChatCollaborator, User)
        .join(User, ChatCollaborator.user_id == User.id)
        .where(ChatCollaborator.chat_id == chat.id)
        .order_by(ChatCollaborator.added_at.asc())
    )
    collaborators = [
        CollaboratorOut(
            id=collab.id,
            user_id=u.id,
            full_name=u.full_name,
            email=u.email,
            community_role=u.community_role,
            avatar_color=u.avatar_color,
            permission=collab.permission,
            added_at=ensure_utc(collab.added_at),
        )
        for collab, u in c_res.all()
    ]

    m_res = await db.execute(
        select(Message)
        .where(Message.chat_id == chat.id)
        .order_by(Message.created_at.asc())
    )
    msgs = list(m_res.scalars().all())
    sender_ids = {m.sender_id for m in msgs if m.sender_id}
    sender_names: dict[str, str] = {}
    if sender_ids:
        su_res = await db.execute(select(User.id, User.full_name).where(User.id.in_(sender_ids)))
        sender_names = {uid: uname for uid, uname in su_res.all()}

    messages_out = [
        MessageOut(
            id=m.id,
            chat_id=m.chat_id,
            sender_id=m.sender_id,
            sender_name=sender_names.get(m.sender_id) if m.sender_id else None,
            role=m.role,
            content=m.content,
            tool_calls=m.tool_calls,
            citations=m.citations,
            attachments=m.attachments,
            artifacts=m.artifacts,
            created_at=ensure_utc(m.created_at),
        )
        for m in msgs
    ]

    base = await _serialize_chat_out(
        db,
        chat,
        user=user,
        collaborator_count=len(collaborators),
        can_edit=can_edit,
    )
    return ChatDetailOut(
        **base.model_dump(),
        collaborators=collaborators,
        messages=messages_out,
    )


async def _list_chats_for_user(
    db: AsyncSession,
    current_user: User,
    *,
    scope: str = "all",
    q: str | None = None,
    space_id: str | None = None,
) -> ChatListOut:
    collab_res = await db.execute(
        select(ChatCollaborator.chat_id, ChatCollaborator.permission).where(
            ChatCollaborator.user_id == current_user.id
        )
    )
    collab_perms: dict[str, str] = {cid: perm for cid, perm in collab_res.all()}
    collab_ids = set(collab_perms.keys())

    if scope == "mine":
        stmt = select(Chat).where(Chat.owner_id == current_user.id)
    elif scope == "shared":
        stmt = select(Chat).where(
            or_(
                Chat.share_mode.in_(("workspace_view", "workspace_collab")),
                Chat.id.in_(collab_ids) if collab_ids else False,
            )
        )
    else:
        stmt = select(Chat).where(
            or_(
                Chat.owner_id == current_user.id,
                Chat.share_mode.in_(("workspace_view", "workspace_collab")),
                Chat.id.in_(collab_ids) if collab_ids else False,
            )
        )

    if space_id is not None:
        mode, resolved_id = await resolve_space_filter(db, space_id)
        space_cond = build_space_column_condition(
            Chat.event_space_id, mode, resolved_id, include_chapter=False
        )
        if space_cond is not None:
            stmt = stmt.where(space_cond)

    res = await db.execute(stmt.order_by(Chat.updated_at.desc()))
    chats = list(res.scalars().all())
    if q and q.strip():
        ql = q.strip().lower()
        chats = [c for c in chats if ql in c.title.lower()]

    if not chats:
        return ChatListOut(items=[], total=0)

    owner_ids = {c.owner_id for c in chats}
    u_res = await db.execute(select(User.id, User.full_name).where(User.id.in_(owner_ids)))
    owners = {uid: uname for uid, uname in u_res.all()}

    chat_ids = [c.id for c in chats]
    cnt_res = await db.execute(
        select(ChatCollaborator.chat_id, func.count(ChatCollaborator.id))
        .where(ChatCollaborator.chat_id.in_(chat_ids))
        .group_by(ChatCollaborator.chat_id)
    )
    collab_counts = {cid: int(cnt) for cid, cnt in cnt_res.all()}

    items: list[ChatOut] = []
    for c in chats:
        can_edit = (
            c.owner_id == current_user.id
            or c.share_mode == "workspace_collab"
            or collab_perms.get(c.id) == "edit"
        )
        items.append(
            ChatOut(
                id=c.id,
                title=c.title,
                owner_id=c.owner_id,
                owner_name=owners.get(c.owner_id, "Organizer"),
                model=c.model,
                active_skill_ids=c.active_skill_ids,
                active_mcp_ids=c.active_mcp_ids,
                share_mode=c.share_mode,
                share_slug=c.share_slug,
                event_space_id=c.event_space_id,
                collaborator_count=collab_counts.get(c.id, 0),
                can_edit=can_edit,
                created_at=ensure_utc(c.created_at),
                updated_at=ensure_utc(c.updated_at),
            )
        )

    return ChatListOut(items=items, total=len(items))


@router.get("/api/v1/chats", response_model=ChatListOut)
async def list_chats(
    scope: str = Query(default="all", pattern="^(mine|shared|all)$"),
    q: str | None = Query(default=None),
    space_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatListOut:
    return await _list_chats_for_user(db, current_user, scope=scope, q=q, space_id=space_id)


@router.get("/api/v1/chats/shared", response_model=ChatListOut)
async def list_shared_chats(
    q: str | None = Query(default=None),
    space_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatListOut:
    return await _list_chats_for_user(db, current_user, scope="shared", q=q, space_id=space_id)


@router.post("/api/v1/chats", response_model=ChatDetailOut, status_code=status.HTTP_201_CREATED)
async def create_chat(
    payload: ChatCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatDetailOut:
    ws = await get_workspace_settings(db)
    model_id = validate_gemini_model(payload.model or ws.default_model)
    resolved_space_id = await resolve_event_space_id(db, payload.event_space_id)

    now = utcnow()
    chat = Chat(
        title=(payload.title or "New Chat").strip() or "New Chat",
        owner_id=current_user.id,
        model=model_id,
        share_mode="private",
        share_slug=None,
        event_space_id=resolved_space_id,
        created_at=now,
        updated_at=now,
    )
    chat.active_skill_ids = payload.active_skill_ids
    chat.active_mcp_ids = payload.active_mcp_ids
    db.add(chat)
    await db.commit()
    await db.refresh(chat)

    return ChatDetailOut(
        id=chat.id,
        title=chat.title,
        owner_id=chat.owner_id,
        owner_name=current_user.full_name,
        model=chat.model,
        active_skill_ids=chat.active_skill_ids,
        active_mcp_ids=chat.active_mcp_ids,
        share_mode=chat.share_mode,
        share_slug=chat.share_slug,
        event_space_id=chat.event_space_id,
        collaborator_count=0,
        can_edit=True,
        collaborators=[],
        messages=[],
        created_at=ensure_utc(chat.created_at),
        updated_at=ensure_utc(chat.updated_at),
    )


@router.get("/api/v1/chats/{chat_id}", response_model=ChatDetailOut)
async def get_chat(
    chat_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatDetailOut:
    chat = await _get_chat_or_404(db, chat_id)
    can_view, _ = await _compute_access(db, chat, current_user)
    if not can_view:
        raise GooglyError(status_code=403, detail="Access denied to this chat", code="FORBIDDEN")
    return await _serialize_chat_detail(db, chat, user=current_user)


@router.patch("/api/v1/chats/{chat_id}", response_model=ChatOut)
async def update_chat(
    chat_id: str,
    payload: ChatUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatOut:
    chat = await _get_chat_or_404(db, chat_id)
    _, can_edit = await _compute_access(db, chat, current_user)
    if not can_edit:
        raise GooglyError(
            status_code=403,
            detail="You do not have edit permission for this chat",
            code="FORBIDDEN",
        )
    if payload.title is not None:
        chat.title = payload.title.strip()
    if payload.model is not None:
        chat.model = validate_gemini_model(payload.model)
    if payload.active_skill_ids is not None:
        chat.active_skill_ids = payload.active_skill_ids
    if payload.active_mcp_ids is not None:
        chat.active_mcp_ids = payload.active_mcp_ids
    if "event_space_id" in payload.model_fields_set:
        chat.event_space_id = await resolve_event_space_id(db, payload.event_space_id)
    chat.updated_at = utcnow()
    await db.commit()
    await db.refresh(chat)
    return await _serialize_chat_out(db, chat, user=current_user, can_edit=True)


@router.delete("/api/v1/chats/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat(
    chat_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    chat = await _get_chat_or_404(db, chat_id)
    if not _can_manage_chat(chat, current_user):
        raise GooglyError(
            status_code=403,
            detail="Only the chat owner (or an admin for shared chats) can delete this chat",
            code="FORBIDDEN",
        )
    await db.delete(chat)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _stream_chat_endpoint(
    chat_id: str,
    payload: ChatStreamRequest,
    current_user: User,
    db: AsyncSession,
) -> StreamingResponse:
    chat = await _get_chat_or_404(db, chat_id)
    _, can_edit = await _compute_access(db, chat, current_user)
    if not can_edit:
        raise GooglyError(
            status_code=403,
            detail="You have view-only access to this chat. Fork it to continue the conversation.",
            code="FORBIDDEN",
        )

    # Validate model synchronously so HTTP 422 is returned immediately on prohibited models (e.g. gemini-2.5-*)
    if payload.model is not None:
        validate_gemini_model(payload.model)
    else:
        validate_gemini_model(chat.model)

    generator = stream_chat_turn(
        db,
        chat=chat,
        user=current_user,
        content=payload.content,
        model_override=payload.model,
        active_skill_ids_override=payload.active_skill_ids,
        active_mcp_ids_override=payload.active_mcp_ids,
        use_kb_grounding=payload.use_kb_grounding,
        referenced_doc_ids=payload.referenced_doc_ids,
        attachment_asset_ids=payload.attachment_asset_ids,
    )
    return StreamingResponse(
        generator,
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/api/v1/chats/{chat_id}/stream")
async def stream_chat(
    chat_id: str,
    payload: ChatStreamRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    return await _stream_chat_endpoint(chat_id, payload, current_user, db)


@router.post("/api/v1/chats/{chat_id}/messages")
async def stream_chat_messages_alias(
    chat_id: str,
    payload: ChatStreamRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    return await _stream_chat_endpoint(chat_id, payload, current_user, db)


@router.post(
    "/api/v1/chats/{chat_id}/messages/{msg_id}/promote-kb",
    response_model=KbDocOut,
    status_code=status.HTTP_201_CREATED,
)
async def promote_message_to_kb(
    chat_id: str,
    msg_id: str,
    payload: MessagePromoteKbRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KbDocOut:
    chat = await _get_chat_or_404(db, chat_id)
    can_view, _ = await _compute_access(db, chat, current_user)
    if not can_view:
        raise GooglyError(status_code=403, detail="Access denied to this chat", code="FORBIDDEN")

    m_res = await db.execute(
        select(Message).where(Message.id == msg_id, Message.chat_id == chat.id)
    )
    msg = m_res.scalar_one_or_none()
    if msg is None:
        raise GooglyError(status_code=404, detail="Message not found", code="MESSAGE_NOT_FOUND")

    doc = await create_kb_document(
        db,
        user=current_user,
        title=(payload.title or f"{chat.title} — Notes").strip(),
        slug=payload.slug,
        content_md=msg.content,
        category=payload.category,
        evidence_tag=payload.evidence_tag,
        status="published" if current_user.is_admin else "pending_review",
        tags=list(dict.fromkeys([*payload.tags, "chat-promoted"])),
        event_space_id=chat.event_space_id,
        change_note=f"Promoted from chat '{chat.title}' ({chat.id})",
    )
    return serialize_kb_doc(doc)


@router.post(
    "/api/v1/chats/{chat_id}/messages/{msg_id}/save-memory",
    response_model=MemoryOut,
    status_code=status.HTTP_201_CREATED,
)
async def save_message_as_memory(
    chat_id: str,
    msg_id: str,
    payload: MessageSaveMemoryRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryOut:
    chat = await _get_chat_or_404(db, chat_id)
    can_view, _ = await _compute_access(db, chat, current_user)
    if not can_view:
        raise GooglyError(status_code=403, detail="Access denied to this chat", code="FORBIDDEN")

    m_res = await db.execute(
        select(Message).where(Message.id == msg_id, Message.chat_id == chat.id)
    )
    msg = m_res.scalar_one_or_none()
    if msg is None:
        raise GooglyError(status_code=404, detail="Message not found", code="MESSAGE_NOT_FOUND")

    scope = payload.scope.strip().lower()
    if scope not in ("user", "global"):
        raise GooglyError(status_code=422, detail="scope must be 'user' or 'global'", code="INVALID_SCOPE")
    if scope == "global" and not current_user.is_admin:
        raise GooglyError(
            status_code=403,
            detail="Only workspace admins can save global memories",
            code="ADMIN_REQUIRED",
        )

    mem_text = (payload.content or msg.content).strip()
    now = utcnow()
    mem = Memory(
        scope=scope,
        owner_id=current_user.id,
        category=payload.category.strip() or "general",
        content=mem_text[:2000],
        source_chat_id=chat.id,
        event_space_id=chat.event_space_id,
        pinned=payload.pinned,
        created_at=now,
        updated_at=now,
    )
    db.add(mem)
    await db.commit()
    await db.refresh(mem)
    return serialize_memory(mem)


@router.patch("/api/v1/chats/{chat_id}/share", response_model=ChatShareResponse)
async def update_chat_share(
    chat_id: str,
    payload: ChatShareExtendedRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatShareResponse:
    chat = await _get_chat_or_404(db, chat_id)
    if not _can_manage_chat(chat, current_user):
        raise GooglyError(
            status_code=403,
            detail="Only the chat owner can change sharing settings",
            code="FORBIDDEN",
        )

    chat.share_mode = payload.share_mode
    if payload.share_mode == "private":
        chat.share_slug = None
    elif not chat.share_slug or payload.regenerate_slug:
        chat.share_slug = _generate_share_slug(chat.title)

    # Optional inline collaborator invites if provided
    if payload.collaborators:
        for collab_req in payload.collaborators:
            if collab_req.user_id == chat.owner_id:
                continue
            target_res = await db.execute(select(User).where(User.id == collab_req.user_id))
            if target_res.scalar_one_or_none() is None:
                continue
            existing_c = await _get_collaborator(db, chat.id, collab_req.user_id)
            if existing_c is not None:
                existing_c.permission = collab_req.permission
            else:
                db.add(
                    ChatCollaborator(
                        chat_id=chat.id,
                        user_id=collab_req.user_id,
                        permission=collab_req.permission,
                        added_at=utcnow(),
                    )
                )

    chat.updated_at = utcnow()
    await db.commit()
    await db.refresh(chat)

    share_url = (
        f"{settings.frontend_base_url.rstrip('/')}/shared/{chat.share_slug}"
        if chat.share_slug
        else None
    )
    return ChatShareResponse(
        share_mode=chat.share_mode,
        share_slug=chat.share_slug,
        share_url=share_url,
    )


@router.post(
    "/api/v1/chats/{chat_id}/collaborators",
    response_model=CollaboratorOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_chat_collaborator(
    chat_id: str,
    payload: CollaboratorAddRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CollaboratorOut:
    chat = await _get_chat_or_404(db, chat_id)
    if not _can_manage_chat(chat, current_user):
        raise GooglyError(
            status_code=403,
            detail="Only the chat owner can add collaborators",
            code="FORBIDDEN",
        )

    u_res = await db.execute(select(User).where(User.id == payload.user_id))
    target = u_res.scalar_one_or_none()
    if target is None:
        raise GooglyError(status_code=404, detail="Collaborator user not found", code="USER_NOT_FOUND")
    if target.id == chat.owner_id:
        raise GooglyError(status_code=400, detail="Chat owner is already a collaborator", code="INVALID_COLLABORATOR")

    existing = await _get_collaborator(db, chat.id, target.id)
    if existing is not None:
        existing.permission = payload.permission
        collab = existing
    else:
        collab = ChatCollaborator(
            chat_id=chat.id,
            user_id=target.id,
            permission=payload.permission,
            added_at=utcnow(),
        )
        db.add(collab)

    await db.commit()
    await db.refresh(collab)
    return CollaboratorOut(
        id=collab.id,
        user_id=target.id,
        full_name=target.full_name,
        email=target.email,
        community_role=target.community_role,
        avatar_color=target.avatar_color,
        permission=collab.permission,
        added_at=ensure_utc(collab.added_at),
    )


@router.delete(
    "/api/v1/chats/{chat_id}/collaborators/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_chat_collaborator(
    chat_id: str,
    user_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    chat = await _get_chat_or_404(db, chat_id)
    if not _can_manage_chat(chat, current_user) and user_id != current_user.id:
        raise GooglyError(
            status_code=403,
            detail="Only the chat owner can remove collaborators",
            code="FORBIDDEN",
        )
    collab = await _get_collaborator(db, chat.id, user_id)
    if collab is None:
        raise GooglyError(status_code=404, detail="Collaborator not found", code="NOT_FOUND")
    await db.delete(collab)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _fork_chat_impl(
    db: AsyncSession,
    source_chat: Chat,
    current_user: User,
) -> ChatDetailOut:
    now = utcnow()
    forked = Chat(
        title=f"{source_chat.title} (Fork)"[:255],
        owner_id=current_user.id,
        model=source_chat.model,
        active_skill_ids_json=source_chat.active_skill_ids_json,
        active_mcp_ids_json=source_chat.active_mcp_ids_json,
        share_mode="private",
        share_slug=None,
        event_space_id=source_chat.event_space_id,
        created_at=now,
        updated_at=now,
    )
    db.add(forked)
    await db.flush()

    m_res = await db.execute(
        select(Message)
        .where(Message.chat_id == source_chat.id)
        .order_by(Message.created_at.asc())
    )
    for m in m_res.scalars().all():
        db.add(
            Message(
                chat_id=forked.id,
                sender_id=m.sender_id,
                role=m.role,
                content=m.content,
                tool_calls_json=m.tool_calls_json,
                citations_json=m.citations_json,
                attachments_json=m.attachments_json,
                artifacts_json=m.artifacts_json,
                created_at=m.created_at,
            )
        )

    await db.commit()
    await db.refresh(forked)
    return await _serialize_chat_detail(db, forked, user=current_user)


@router.post(
    "/api/v1/chats/{chat_id}/fork",
    response_model=ChatDetailOut,
    status_code=status.HTTP_201_CREATED,
)
async def fork_chat_by_id(
    chat_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatDetailOut:
    chat = await _get_chat_or_404(db, chat_id)
    can_view, _ = await _compute_access(db, chat, current_user)
    if not can_view:
        raise GooglyError(status_code=403, detail="Access denied to fork this chat", code="FORBIDDEN")
    return await _fork_chat_impl(db, chat, current_user)


@router.get("/api/v1/shared/{share_slug}", response_model=ChatDetailOut)
async def get_shared_chat_by_slug(
    share_slug: str,
    optional_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> ChatDetailOut:
    res = await db.execute(select(Chat).where(Chat.share_slug == share_slug))
    chat = res.scalar_one_or_none()
    if chat is None or chat.share_mode == "private":
        raise GooglyError(status_code=404, detail="Shared chat not found", code="SHARED_CHAT_NOT_FOUND")

    if chat.share_mode != "link_view" and optional_user is None:
        raise GooglyError(
            status_code=401,
            detail="Sign in to view this workspace-shared chat",
            code="AUTH_REQUIRED",
            headers={"WWW-Authenticate": "Bearer"},
        )

    can_view, _ = await _compute_access(db, chat, optional_user)
    if not can_view:
        raise GooglyError(status_code=403, detail="Access denied to this shared chat", code="FORBIDDEN")
    return await _serialize_chat_detail(db, chat, user=optional_user)


@router.post(
    "/api/v1/shared/{share_slug}/fork",
    response_model=ChatDetailOut,
    status_code=status.HTTP_201_CREATED,
)
async def fork_shared_chat_by_slug(
    share_slug: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChatDetailOut:
    res = await db.execute(select(Chat).where(Chat.share_slug == share_slug))
    chat = res.scalar_one_or_none()
    if chat is None or chat.share_mode == "private":
        raise GooglyError(status_code=404, detail="Shared chat not found", code="SHARED_CHAT_NOT_FOUND")
    can_view, _ = await _compute_access(db, chat, current_user)
    if not can_view:
        raise GooglyError(status_code=403, detail="Access denied to fork this chat", code="FORBIDDEN")
    return await _fork_chat_impl(db, chat, current_user)
