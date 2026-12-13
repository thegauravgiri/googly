from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models._helpers import ensure_utc, new_uuid, utcnow

COMMUNITY_ROLES: tuple[str, ...] = (
    "community_lead",
    "technical",
    "design",
    "media",
    "partnerships",
    "logistics",
    "volunteer",
)

ROLE_AVATAR_COLORS: dict[str, str] = {
    "community_lead": "#18181B",
    "technical": "#4285F4",
    "design": "#8E24AA",
    "media": "#EA4335",
    "partnerships": "#FBBC04",
    "logistics": "#34A853",
    "volunteer": "#0F766E",
}


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    community_role: Mapped[str] = mapped_column(String(40), nullable=False, default="volunteer")
    avatar_color: Mapped[str] = mapped_column(String(20), nullable=False, default="#4285F4")
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    byok_gemini_key_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    google_oauth_tokens_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    # Relationships
    memories = relationship("Memory", back_populates="owner", cascade="all, delete-orphan")
    chats = relationship("Chat", back_populates="owner", cascade="all, delete-orphan")
    mcp_tokens = relationship("McpToken", back_populates="user", cascade="all, delete-orphan")

    def get_google_oauth_payload(self) -> dict[str, Any] | None:
        if not self.google_oauth_tokens_enc:
            return None
        from app.security import secret_vault

        try:
            return secret_vault.decrypt_json(self.google_oauth_tokens_enc)
        except Exception:
            return None


class Invite(Base):
    __tablename__ = "invites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    community_role: Mapped[str] = mapped_column(String(40), nullable=False, default="technical")
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    accepted_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    @property
    def computed_status(self) -> str:
        if self.accepted_by_id is not None:
            return "accepted"
        exp = ensure_utc(self.expires_at)
        if exp is not None and exp <= utcnow():
            return "expired"
        return "pending"


class WorkspaceSettings(Base):
    __tablename__ = "workspace_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    workspace_name: Mapped[str] = mapped_column(
        String(120), nullable=False, default="GDG Kathmandu"
    )
    workspace_gemini_key_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_model: Mapped[str] = mapped_column(
        String(64), nullable=False, default="gemini-4-hydrogen"
    )
    google_client_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    google_client_secret_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    google_redirect_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    vertex_project_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    vertex_location: Mapped[str] = mapped_column(String(64), nullable=False, default="us-central1")
    antigravity_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
