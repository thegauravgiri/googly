from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field

from app.schemas.common import GooglyBaseModel

CommunityRoleLiteral = Literal[
    "community_lead",
    "technical",
    "design",
    "media",
    "partnerships",
    "logistics",
    "volunteer",
]


class UserOut(GooglyBaseModel):
    id: str
    email: str
    full_name: str
    community_role: str
    avatar_color: str
    is_admin: bool
    has_byok_key: bool = False
    byok_gemini_key_masked: str | None = None
    google_connected: bool = False
    google_email: str | None = None
    vertex_enabled: bool = False
    created_at: datetime


class AuthResponse(GooglyBaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class RegisterRequest(GooglyBaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    community_role: CommunityRoleLiteral = "volunteer"
    invite_token: str | None = None


class LoginRequest(GooglyBaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UpdateMeRequest(GooglyBaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    avatar_color: str | None = Field(default=None, min_length=4, max_length=20)
    byok_gemini_key: str | None = None
    vertex_enabled: bool | None = None


class InviteCreateRequest(GooglyBaseModel):
    email: EmailStr | None = None
    community_role: CommunityRoleLiteral = "technical"
    expires_in_days: int = Field(default=7, ge=1, le=90)


class InviteOut(GooglyBaseModel):
    id: str
    token: str
    invite_url: str
    email: str | None = None
    community_role: str
    created_by_id: str | None = None
    accepted_by_id: str | None = None
    expires_at: datetime
    created_at: datetime
    status: Literal["pending", "accepted", "expired"]


class InviteListOut(GooglyBaseModel):
    items: list[InviteOut]
    total: int


class InviteVerifyOut(GooglyBaseModel):
    valid: bool
    email: str | None = None
    community_role: str
    workspace_name: str
    expires_at: datetime
    invited_by_name: str | None = None


class InviteAcceptRequest(GooglyBaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)


class TeamMemberUpdateRequest(GooglyBaseModel):
    community_role: CommunityRoleLiteral | None = None
    is_admin: bool | None = None


class TeamListOut(GooglyBaseModel):
    items: list[UserOut]
    total: int


class WorkspaceSettingsOut(GooglyBaseModel):
    workspace_name: str
    has_workspace_gemini_key: bool = False
    workspace_gemini_key_masked: str | None = None
    default_model: str
    google_client_id: str | None = None
    has_google_client_secret: bool = False
    google_redirect_uri: str | None = None
    vertex_project_id: str | None = None
    vertex_location: str = "us-central1"
    antigravity_enabled: bool = False
    antigravity_sdk_installed: bool = False
    active_credential_source: Literal[
        "byok", "vertex_oauth", "workspace_key", "env_fallback", "none"
    ] = "none"
    updated_at: datetime


class WorkspaceSettingsUpdateRequest(GooglyBaseModel):
    workspace_name: str | None = Field(default=None, min_length=1, max_length=120)
    workspace_gemini_key: str | None = None
    default_model: str | None = None
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None
    vertex_project_id: str | None = None
    vertex_location: str | None = None
    antigravity_enabled: bool | None = None


class UserAiSettingsUpdateRequest(GooglyBaseModel):
    byok_gemini_key: str | None = None
    vertex_enabled: bool | None = None


class AiTestRequest(GooglyBaseModel):
    target: Literal["resolved", "byok", "workspace"] = "resolved"


class AiTestResponse(GooglyBaseModel):
    ok: bool
    source: str
    latency_ms: int
    detail: str
