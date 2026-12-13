from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.schemas.common import GooglyBaseModel

ShareModeLiteral = Literal["private", "workspace_view", "workspace_collab", "link_view"]
CollaboratorPermissionLiteral = Literal["view", "edit"]


class CitationItem(GooglyBaseModel):
    doc_id: str
    slug: str
    title: str
    evidence_tag: str
    excerpt: str = ""
    score: float = 0.0


class ToolCallItem(GooglyBaseModel):
    id: str
    name: str
    source: str = "builtin"
    args: dict[str, Any] = Field(default_factory=dict)
    result: Any = None
    duration_ms: int = 0
    status: str = "ok"


class ChatAssetOut(GooglyBaseModel):
    id: str
    chat_id: str | None = None
    owner_id: str | None = None
    event_space_id: str | None = None
    filename: str
    mime_type: str
    source: str
    prompt: str | None = None
    width: int
    height: int
    size_bytes: int
    url: str
    created_at: datetime


class ChatAssetListOut(GooglyBaseModel):
    items: list[ChatAssetOut]
    total: int


class ChatAssetDataUrlOut(GooglyBaseModel):
    id: str
    mime_type: str
    data_url: str


class ChatArtifactOut(GooglyBaseModel):
    id: str
    chat_id: str
    message_id: str | None = None
    owner_id: str | None = None
    title: str
    artifact_type: str = "html"
    width: int = 1080
    height: int = 1080
    html_code: str
    asset_ids: list[str] = Field(default_factory=list)
    version: int = 1
    created_at: datetime


class ChatArtifactListOut(GooglyBaseModel):
    items: list[ChatArtifactOut]
    total: int


class MessageOut(GooglyBaseModel):
    id: str
    chat_id: str
    sender_id: str | None = None
    sender_name: str | None = None
    role: str
    content: str
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    attachments: list[dict[str, Any]] = Field(default_factory=list)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime


class CollaboratorOut(GooglyBaseModel):
    id: str
    user_id: str
    full_name: str
    email: str
    community_role: str
    avatar_color: str
    permission: str
    added_at: datetime


class CollaboratorAddRequest(GooglyBaseModel):
    user_id: str
    permission: CollaboratorPermissionLiteral = "view"


class ChatOut(GooglyBaseModel):
    id: str
    title: str
    owner_id: str
    owner_name: str
    model: str
    active_skill_ids: list[str] = Field(default_factory=list)
    active_mcp_ids: list[str] = Field(default_factory=list)
    share_mode: str
    share_slug: str | None = None
    event_space_id: str | None = None
    collaborator_count: int = 0
    can_edit: bool = True
    created_at: datetime
    updated_at: datetime


class ChatListOut(GooglyBaseModel):
    items: list[ChatOut]
    total: int


class ChatDetailOut(ChatOut):
    collaborators: list[CollaboratorOut] = Field(default_factory=list)
    messages: list[MessageOut] = Field(default_factory=list)


class ChatCreateRequest(GooglyBaseModel):
    title: str = Field(default="New Chat", max_length=255)
    model: str | None = None
    active_skill_ids: list[str] = Field(default_factory=list)
    active_mcp_ids: list[str] = Field(default_factory=list)
    event_space_id: str | None = Field(default=None, max_length=128)


class ChatUpdateRequest(GooglyBaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    model: str | None = None
    active_skill_ids: list[str] | None = None
    active_mcp_ids: list[str] | None = None
    event_space_id: str | None = Field(default=None, max_length=128)


class ChatStreamRequest(GooglyBaseModel):
    content: str = Field(min_length=1)
    model: str | None = None
    active_skill_ids: list[str] | None = None
    active_mcp_ids: list[str] | None = None
    use_kb_grounding: bool = True
    referenced_doc_ids: list[str] = Field(default_factory=list)
    attachment_asset_ids: list[str] = Field(default_factory=list)


class ChatShareRequest(GooglyBaseModel):
    share_mode: ShareModeLiteral
    regenerate_slug: bool = False


class ChatShareResponse(GooglyBaseModel):
    share_mode: str
    share_slug: str | None = None
    share_url: str | None = None
