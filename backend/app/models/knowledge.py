from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models._helpers import dump_json, load_json_list, new_uuid, utcnow


class KbDocument(Base):
    __tablename__ = "kb_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    slug: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(
        String(80), nullable=False, default="Event Operations"
    )
    evidence_tag: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_review", index=True
    )
    content_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    draft_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    draft_content_md: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    google_doc_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    event_space_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("event_spaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    embedding_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    embedding_content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    revisions = relationship(
        "KbRevision",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="KbRevision.version.desc()",
    )

    @property
    def has_draft(self) -> bool:
        return self.draft_content_md is not None or self.draft_title is not None

    @property
    def tags(self) -> list[str]:
        return [str(t) for t in load_json_list(self.tags_json)]

    @tags.setter
    def tags(self, value: list[str]) -> None:
        cleaned = [str(t).strip() for t in value if str(t).strip()]
        self.tags_json = dump_json(cleaned)

    @property
    def embedding_vector(self) -> list[float] | None:
        raw = self.embedding_json
        if not raw:
            return None
        try:
            parsed = json.loads(raw)
        except (TypeError, ValueError):
            return None
        if not isinstance(parsed, list) or not parsed:
            return None
        try:
            return [float(x) for x in parsed]
        except (TypeError, ValueError):
            return None

    def set_embedding(
        self,
        vec: list[float] | None,
        model: str | None,
        content_hash: str | None,
    ) -> None:
        if not vec:
            self.embedding_json = None
            self.embedding_model = None
            self.embedding_content_hash = None
            return
        rounded = [round(float(x), 6) for x in vec]
        self.embedding_json = json.dumps(rounded, separators=(",", ":"))
        self.embedding_model = model
        self.embedding_content_hash = content_hash


class KbRevision(Base):
    __tablename__ = "kb_revisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    doc_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("kb_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    change_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    edited_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    document = relationship("KbDocument", back_populates="revisions")
    editor = relationship("User", foreign_keys=[edited_by_id])


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    role_tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    content_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_builtin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    event_space_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("event_spaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    @property
    def role_tags(self) -> list[str]:
        return [str(r) for r in load_json_list(self.role_tags_json)]

    @role_tags.setter
    def role_tags(self, value: list[str]) -> None:
        cleaned = [str(r).strip() for r in value if str(r).strip()]
        self.role_tags_json = dump_json(cleaned)


class Reference(Base):
    __tablename__ = "references"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    ref_type: Mapped[str] = mapped_column(String(32), nullable=False, default="url")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content_snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    promoted_kb_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("kb_documents.id", ondelete="SET NULL"), nullable=True
    )
    event_space_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("event_spaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )

    @property
    def tags(self) -> list[str]:
        return [str(t) for t in load_json_list(self.tags_json)]

    @tags.setter
    def tags(self, value: list[str]) -> None:
        cleaned = [str(t).strip() for t in value if str(t).strip()]
        self.tags_json = dump_json(cleaned)


class Memory(Base):
    __tablename__ = "memories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    scope: Mapped[str] = mapped_column(String(16), nullable=False, default="user", index=True)
    owner_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source_chat_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("chats.id", ondelete="SET NULL"), nullable=True
    )
    event_space_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("event_spaces.id", ondelete="SET NULL"), nullable=True, index=True
    )
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    embedding_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    embedding_content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_accessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    access_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    owner = relationship("User", back_populates="memories")

    @property
    def embedding_vector(self) -> list[float] | None:
        raw = self.embedding_json
        if not raw:
            return None
        try:
            parsed = json.loads(raw)
        except (TypeError, ValueError):
            return None
        if not isinstance(parsed, list) or not parsed:
            return None
        try:
            return [float(x) for x in parsed]
        except (TypeError, ValueError):
            return None

    def set_embedding(
        self,
        vec: list[float] | None,
        model: str | None,
        content_hash: str | None,
    ) -> None:
        if not vec:
            self.embedding_json = None
            self.embedding_model = None
            self.embedding_content_hash = None
            return
        rounded = [round(float(x), 6) for x in vec]
        self.embedding_json = json.dumps(rounded, separators=(",", ":"))
        self.embedding_model = model
        self.embedding_content_hash = content_hash
