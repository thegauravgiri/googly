from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models._helpers import dump_json, load_json_list, new_uuid, utcnow


class Chat(Base):
    __tablename__ = "chats"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="New Chat")
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model: Mapped[str] = mapped_column(
        String(64), nullable=False, default="gemini-4-hydrogen"
    )
    active_skill_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    active_mcp_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    share_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="private", index=True
    )
    share_slug: Mapped[str | None] = mapped_column(
        String(64), unique=True, nullable=True, index=True
    )
    event_space_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("event_spaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    summary_md: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_message_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    owner = relationship("User", back_populates="chats")
    collaborators = relationship(
        "ChatCollaborator",
        back_populates="chat",
        cascade="all, delete-orphan",
    )
    messages = relationship(
        "Message",
        back_populates="chat",
        cascade="all, delete-orphan",
        order_by="Message.created_at.asc()",
    )
    artifacts = relationship(
        "ChatArtifact",
        back_populates="chat",
        cascade="all, delete-orphan",
        order_by="ChatArtifact.version.asc()",
    )

    @property
    def active_skill_ids(self) -> list[str]:
        return [str(s) for s in load_json_list(self.active_skill_ids_json)]

    @active_skill_ids.setter
    def active_skill_ids(self, value: list[str]) -> None:
        self.active_skill_ids_json = dump_json([str(s) for s in value])

    @property
    def active_mcp_ids(self) -> list[str]:
        return [str(m) for m in load_json_list(self.active_mcp_ids_json)]

    @active_mcp_ids.setter
    def active_mcp_ids(self, value: list[str]) -> None:
        self.active_mcp_ids_json = dump_json([str(m) for m in value])


class ChatCollaborator(Base):
    __tablename__ = "chat_collaborators"
    __table_args__ = (UniqueConstraint("chat_id", "user_id", name="uq_chat_collaborator"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    chat_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chats.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    permission: Mapped[str] = mapped_column(String(16), nullable=False, default="view")
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    chat = relationship("Chat", back_populates="collaborators")
    user = relationship("User", foreign_keys=[user_id])


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    chat_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chats.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sender_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tool_calls_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    citations_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    attachments_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]", server_default="[]"
    )
    artifacts_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]", server_default="[]"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    chat = relationship("Chat", back_populates="messages")
    sender = relationship("User", foreign_keys=[sender_id])

    @property
    def tool_calls(self) -> list[dict[str, Any]]:
        return load_json_list(self.tool_calls_json)

    @tool_calls.setter
    def tool_calls(self, value: list[dict[str, Any]]) -> None:
        self.tool_calls_json = dump_json(value)

    @property
    def citations(self) -> list[dict[str, Any]]:
        return load_json_list(self.citations_json)

    @citations.setter
    def citations(self, value: list[dict[str, Any]]) -> None:
        self.citations_json = dump_json(value)

    @property
    def attachments(self) -> list[dict[str, Any]]:
        return load_json_list(self.attachments_json)

    @attachments.setter
    def attachments(self, value: list[dict[str, Any]]) -> None:
        self.attachments_json = dump_json(value)

    @property
    def artifacts(self) -> list[dict[str, Any]]:
        return load_json_list(self.artifacts_json)

    @artifacts.setter
    def artifacts(self, value: list[dict[str, Any]]) -> None:
        self.artifacts_json = dump_json(value)


class ChatAsset(Base):
    __tablename__ = "chat_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    chat_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("chats.id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    event_space_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("event_spaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False, default="image.png")
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False, default="image/png")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="upload")
    prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    data_b64: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    chat = relationship("Chat", foreign_keys=[chat_id])
    owner = relationship("User", foreign_keys=[owner_id])


class ChatArtifact(Base):
    __tablename__ = "chat_artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    chat_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chats.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("messages.id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="Untitled Artifact")
    artifact_type: Mapped[str] = mapped_column(String(32), nullable=False, default="html")
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=1080)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=1080)
    html_code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    asset_ids_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]", server_default="[]"
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    chat = relationship("Chat", back_populates="artifacts")
    message = relationship("Message", foreign_keys=[message_id])
    owner = relationship("User", foreign_keys=[owner_id])

    @property
    def asset_ids(self) -> list[str]:
        return [str(a) for a in load_json_list(self.asset_ids_json)]

    @asset_ids.setter
    def asset_ids(self, value: list[str]) -> None:
        self.asset_ids_json = dump_json([str(a) for a in value])
