from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models._helpers import dump_json, load_json_dict, load_json_list, new_uuid, utcnow

DEFAULT_MCP_SCOPES_JSON = (
    '["kb:read","kb:write","skills:read","skills:write",'
    '"memory:read","memory:write","references:read","references:write","chats:read"]'
)


class McpServer(Base):
    __tablename__ = "mcp_servers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    transport: Mapped[str] = mapped_column(
        String(32), nullable=False, default="streamable_http"
    )
    endpoint_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    command_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    headers_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tools_cache_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    @property
    def command(self) -> dict[str, Any] | None:
        if not self.command_json:
            return None
        parsed = load_json_dict(self.command_json)
        return parsed or None

    @command.setter
    def command(self, value: dict[str, Any] | None) -> None:
        self.command_json = dump_json(value) if value is not None else None

    @property
    def tools_cache(self) -> list[dict[str, Any]]:
        return load_json_list(self.tools_cache_json)

    @tools_cache.setter
    def tools_cache(self, value: list[dict[str, Any]]) -> None:
        self.tools_cache_json = dump_json(value)


class McpToken(Base):
    __tablename__ = "mcp_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    scopes_json: Mapped[str] = mapped_column(
        Text, nullable=False, default=DEFAULT_MCP_SCOPES_JSON
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    user = relationship("User", back_populates="mcp_tokens")

    @property
    def scopes(self) -> list[str]:
        return [str(s) for s in load_json_list(self.scopes_json)]

    @scopes.setter
    def scopes(self, value: list[str]) -> None:
        self.scopes_json = dump_json([str(s) for s in value])


class SocialDesign(Base):
    __tablename__ = "social_designs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    template_id: Mapped[str] = mapped_column(
        String(64), nullable=False, default="speaker_spotlight"
    )
    aspect_ratio: Mapped[str] = mapped_column(String(16), nullable=False, default="4:5")
    theme_id: Mapped[str] = mapped_column(
        String(64), nullable=False, default="dark_blocky_devfest"
    )
    config_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    generated_copy_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    preview_data_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    @property
    def config(self) -> dict[str, Any]:
        return load_json_dict(self.config_json)

    @config.setter
    def config(self, value: dict[str, Any]) -> None:
        self.config_json = dump_json(value)

    @property
    def generated_copy(self) -> dict[str, Any]:
        return load_json_dict(self.generated_copy_json)

    @generated_copy.setter
    def generated_copy(self, value: dict[str, Any]) -> None:
        self.generated_copy_json = dump_json(value)
