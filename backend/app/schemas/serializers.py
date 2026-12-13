from __future__ import annotations

from app.config import settings
from app.models import (
    EventSpace,
    Invite,
    KbDocument,
    KbRevision,
    McpServer,
    McpToken,
    Memory,
    Reference,
    Skill,
    SocialDesign,
    User,
    WorkspaceSettings,
    ensure_utc,
)
from app.schemas.auth import InviteOut, UserOut, WorkspaceSettingsOut
from app.schemas.integrations import McpServerOut, McpTokenOut, SocialDesignOut
from app.schemas.knowledge import (
    KbDocOut,
    KbRevisionOut,
    MemoryOut,
    ReferenceOut,
    SkillOut,
)
from app.schemas.spaces import EventSpaceOut
from app.security import mask_secret, secret_vault


def serialize_user(user: User, *, include_private: bool = True) -> UserOut:
    oauth = user.get_google_oauth_payload() or {}
    masked_byok = None
    if include_private and user.byok_gemini_key_enc:
        try:
            masked_byok = mask_secret(secret_vault.decrypt(user.byok_gemini_key_enc))
        except Exception:
            masked_byok = "••••"
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        community_role=user.community_role,
        avatar_color=user.avatar_color,
        is_admin=user.is_admin,
        has_byok_key=bool(user.byok_gemini_key_enc) if include_private else False,
        byok_gemini_key_masked=masked_byok,
        google_connected=bool(user.google_oauth_tokens_enc and oauth.get("access_token"))
        if include_private
        else False,
        google_email=oauth.get("email") if include_private else None,
        vertex_enabled=bool(oauth.get("vertex_enabled", False)) if include_private else False,
        created_at=ensure_utc(user.created_at),
    )


def serialize_invite(invite: Invite) -> InviteOut:
    base = settings.frontend_base_url.rstrip("/")
    return InviteOut(
        id=invite.id,
        token=invite.token,
        invite_url=f"{base}/invite/{invite.token}",
        email=invite.email,
        community_role=invite.community_role,
        created_by_id=invite.created_by_id,
        accepted_by_id=invite.accepted_by_id,
        expires_at=ensure_utc(invite.expires_at),
        created_at=ensure_utc(invite.created_at),
        status=invite.computed_status,
    )


def resolve_active_credential_source(
    user: User,
    ws: WorkspaceSettings,
) -> str:
    if user.byok_gemini_key_enc:
        return "byok"
    oauth = user.get_google_oauth_payload() or {}
    scopes = oauth.get("scopes") or []
    has_vertex_scope = any("cloud-platform" in str(s) for s in scopes)
    if oauth.get("vertex_enabled") and has_vertex_scope and ws.vertex_project_id:
        return "vertex_oauth"
    if ws.workspace_gemini_key_enc:
        return "workspace_key"
    if settings.fallback_gemini_api_key:
        return "env_fallback"
    return "none"


def serialize_workspace_settings(
    ws: WorkspaceSettings,
    user: User,
) -> WorkspaceSettingsOut:
    masked_ws_key = None
    if ws.workspace_gemini_key_enc:
        try:
            masked_ws_key = mask_secret(secret_vault.decrypt(ws.workspace_gemini_key_enc))
        except Exception:
            masked_ws_key = "••••"
    effective_client_id = ws.google_client_id or settings.google_client_id
    has_google_secret = bool(ws.google_client_secret_enc or settings.google_client_secret)
    effective_redirect = ws.google_redirect_uri or settings.google_redirect_uri
    return WorkspaceSettingsOut(
        workspace_name=ws.workspace_name,
        has_workspace_gemini_key=bool(ws.workspace_gemini_key_enc),
        workspace_gemini_key_masked=masked_ws_key,
        default_model=ws.default_model,
        google_client_id=effective_client_id,
        has_google_client_secret=has_google_secret,
        google_redirect_uri=effective_redirect,
        vertex_project_id=ws.vertex_project_id,
        vertex_location=ws.vertex_location,
        antigravity_enabled=ws.antigravity_enabled,
        antigravity_sdk_installed=settings.antigravity_sdk_installed,
        active_credential_source=resolve_active_credential_source(user, ws),
        updated_at=ensure_utc(ws.updated_at),
    )


def serialize_kb_doc(doc: KbDocument) -> KbDocOut:
    return KbDocOut(
        id=doc.id,
        slug=doc.slug,
        title=doc.title,
        category=doc.category,
        evidence_tag=doc.evidence_tag,
        status=doc.status,
        content_md=doc.content_md,
        has_draft=doc.has_draft,
        draft_title=doc.draft_title,
        draft_content_md=doc.draft_content_md,
        tags=doc.tags,
        source_path=doc.source_path,
        google_doc_id=doc.google_doc_id,
        event_space_id=doc.event_space_id,
        has_embedding=bool(doc.embedding_json),
        embedding_model=doc.embedding_model,
        version=doc.version,
        created_by_id=doc.created_by_id,
        updated_by_id=doc.updated_by_id,
        created_at=ensure_utc(doc.created_at),
        updated_at=ensure_utc(doc.updated_at),
    )


def serialize_kb_revision(rev: KbRevision, edited_by_name: str | None = None) -> KbRevisionOut:
    return KbRevisionOut(
        id=rev.id,
        doc_id=rev.doc_id,
        version=rev.version,
        content_md=rev.content_md,
        change_note=rev.change_note,
        edited_by_id=rev.edited_by_id,
        edited_by_name=edited_by_name,
        created_at=ensure_utc(rev.created_at),
    )


def serialize_skill(skill: Skill) -> SkillOut:
    return SkillOut(
        id=skill.id,
        slug=skill.slug,
        name=skill.name,
        description=skill.description,
        role_tags=skill.role_tags,
        content_md=skill.content_md,
        is_builtin=skill.is_builtin,
        event_space_id=skill.event_space_id,
        created_by_id=skill.created_by_id,
        updated_at=ensure_utc(skill.updated_at),
    )


def serialize_reference(ref: Reference) -> ReferenceOut:
    return ReferenceOut(
        id=ref.id,
        title=ref.title,
        url=ref.url,
        ref_type=ref.ref_type,
        summary=ref.summary,
        content_snippet=ref.content_snippet,
        tags=ref.tags,
        created_by_id=ref.created_by_id,
        promoted_kb_id=ref.promoted_kb_id,
        event_space_id=ref.event_space_id,
        created_at=ensure_utc(ref.created_at),
    )


def serialize_memory(mem: Memory) -> MemoryOut:
    return MemoryOut(
        id=mem.id,
        scope=mem.scope,
        owner_id=mem.owner_id,
        category=mem.category,
        content=mem.content,
        source_chat_id=mem.source_chat_id,
        event_space_id=mem.event_space_id,
        pinned=mem.pinned,
        created_at=ensure_utc(mem.created_at),
        updated_at=ensure_utc(mem.updated_at),
    )


def serialize_mcp_server(server: McpServer) -> McpServerOut:
    return McpServerOut(
        id=server.id,
        name=server.name,
        transport=server.transport,
        endpoint_url=server.endpoint_url,
        command=server.command,
        has_headers=bool(server.headers_enc),
        enabled=server.enabled,
        tools=server.tools_cache,
        last_checked_at=ensure_utc(server.last_checked_at),
        last_status=server.last_status,
        created_by_id=server.created_by_id,
        created_at=ensure_utc(server.created_at),
    )


def serialize_mcp_token(token: McpToken) -> McpTokenOut:
    return McpTokenOut(
        id=token.id,
        name=token.name,
        token_prefix=token.token_prefix,
        scopes=token.scopes,
        last_used_at=ensure_utc(token.last_used_at),
        revoked_at=ensure_utc(token.revoked_at),
        created_at=ensure_utc(token.created_at),
    )


def serialize_social_design(design: SocialDesign) -> SocialDesignOut:
    return SocialDesignOut(
        id=design.id,
        title=design.title,
        template_id=design.template_id,
        aspect_ratio=design.aspect_ratio,
        theme_id=design.theme_id,
        config=design.config,
        generated_copy=design.generated_copy,
        preview_data_url=design.preview_data_url,
        created_by_id=design.created_by_id,
        created_at=ensure_utc(design.created_at),
        updated_at=ensure_utc(design.updated_at),
    )


def serialize_event_space(
    space: EventSpace,
    *,
    kb_count: int = 0,
    chat_count: int = 0,
    memory_count: int = 0,
    reference_count: int = 0,
) -> EventSpaceOut:
    return EventSpaceOut(
        id=space.id,
        slug=space.slug,
        name=space.name,
        description=space.description,
        event_dates=space.event_dates,
        venue=space.venue,
        brand_guidelines_md=space.brand_guidelines_md,
        accent_color=space.accent_color,
        status=space.status,
        is_default=space.is_default,
        created_by_id=space.created_by_id,
        kb_count=kb_count,
        chat_count=chat_count,
        memory_count=memory_count,
        reference_count=reference_count,
        created_at=ensure_utc(space.created_at),
        updated_at=ensure_utc(space.updated_at),
    )
