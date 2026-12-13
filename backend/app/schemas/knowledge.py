from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import GooglyBaseModel

EvidenceTagLiteral = Literal["published", "organizer_provided", "draft"]
KbStatusLiteral = Literal["published", "pending_review", "archived"]
ReferenceTypeLiteral = Literal["url", "google_doc", "drive", "note", "asset"]
MemoryScopeLiteral = Literal["user", "global"]


class KbDocOut(GooglyBaseModel):
    id: str
    slug: str
    title: str
    category: str
    evidence_tag: str
    status: str
    content_md: str
    has_draft: bool = False
    draft_title: str | None = None
    draft_content_md: str | None = None
    tags: list[str] = Field(default_factory=list)
    source_path: str | None = None
    google_doc_id: str | None = None
    event_space_id: str | None = None
    has_embedding: bool = False
    embedding_model: str | None = None
    version: int
    created_by_id: str | None = None
    updated_by_id: str | None = None
    created_at: datetime
    updated_at: datetime


class KbListOut(GooglyBaseModel):
    items: list[KbDocOut]
    total: int
    pending_review_count: int = 0
    search_mode: Literal["hybrid", "lexical"] = "lexical"


class KbReindexEmbeddingsRequest(GooglyBaseModel):
    force: bool = False
    space_id: str | None = Field(default=None, max_length=128)
    limit: int | None = Field(default=None, ge=1, le=500)


class KbReindexEmbeddingsOut(GooglyBaseModel):
    model: str
    dimensions: int
    indexed: int
    skipped: int
    failed: int
    total_checked: int


class KbCreateRequest(GooglyBaseModel):
    title: str = Field(min_length=1, max_length=255)
    slug: str | None = Field(default=None, max_length=160)
    category: str = Field(default="Event Operations", max_length=80)
    evidence_tag: EvidenceTagLiteral = "draft"
    status: KbStatusLiteral = "published"
    content_md: str = ""
    tags: list[str] = Field(default_factory=list)
    source_path: str | None = Field(default=None, max_length=512)
    google_doc_id: str | None = Field(default=None, max_length=128)
    event_space_id: str | None = Field(default=None, max_length=128)
    change_note: str = Field(default="Initial version", max_length=500)


class KbUpdateRequest(GooglyBaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    category: str | None = Field(default=None, max_length=80)
    evidence_tag: EvidenceTagLiteral | None = None
    status: KbStatusLiteral | None = None
    content_md: str | None = None
    tags: list[str] | None = None
    source_path: str | None = Field(default=None, max_length=512)
    event_space_id: str | None = Field(default=None, max_length=128)
    change_note: str = Field(default="Updated document", max_length=500)


class KbApproveRequest(GooglyBaseModel):
    evidence_tag: EvidenceTagLiteral | None = None
    change_note: str = Field(default="Approved by admin", max_length=500)


class KbRejectRequest(GooglyBaseModel):
    change_note: str = Field(default="Rejected during review", max_length=500)
    archive: bool = True


class KbRevisionOut(GooglyBaseModel):
    id: str
    doc_id: str
    version: int
    content_md: str
    change_note: str
    edited_by_id: str | None = None
    edited_by_name: str | None = None
    created_at: datetime


class KbRevisionListOut(GooglyBaseModel):
    items: list[KbRevisionOut]
    total: int


# --- Skills ---


class SkillOut(GooglyBaseModel):
    id: str
    slug: str
    name: str
    description: str
    role_tags: list[str] = Field(default_factory=list)
    content_md: str
    is_builtin: bool
    event_space_id: str | None = None
    created_by_id: str | None = None
    updated_at: datetime


class SkillListOut(GooglyBaseModel):
    items: list[SkillOut]
    total: int


class SkillCreateRequest(GooglyBaseModel):
    slug: str | None = Field(default=None, max_length=120)
    name: str = Field(min_length=1, max_length=160)
    description: str = ""
    role_tags: list[str] = Field(default_factory=list)
    content_md: str = ""
    event_space_id: str | None = Field(default=None, max_length=128)


class SkillUpdateRequest(GooglyBaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None
    role_tags: list[str] | None = None
    content_md: str | None = None
    event_space_id: str | None = Field(default=None, max_length=128)


class SkillImportMarkdownRequest(GooglyBaseModel):
    content_md: str = Field(min_length=1)
    slug: str | None = Field(default=None, max_length=120)
    role_tags: list[str] = Field(default_factory=list)
    event_space_id: str | None = Field(default=None, max_length=128)


# --- References ---


class ReferenceOut(GooglyBaseModel):
    id: str
    title: str
    url: str | None = None
    ref_type: str
    summary: str
    content_snippet: str
    tags: list[str] = Field(default_factory=list)
    created_by_id: str | None = None
    promoted_kb_id: str | None = None
    event_space_id: str | None = None
    created_at: datetime


class ReferenceListOut(GooglyBaseModel):
    items: list[ReferenceOut]
    total: int


class ReferenceCreateRequest(GooglyBaseModel):
    title: str = Field(min_length=1, max_length=255)
    url: str | None = Field(default=None, max_length=1024)
    ref_type: ReferenceTypeLiteral | None = None
    summary: str = ""
    content_snippet: str = ""
    tags: list[str] = Field(default_factory=list)
    event_space_id: str | None = Field(default=None, max_length=128)


class ReferenceUpdateRequest(GooglyBaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    url: str | None = Field(default=None, max_length=1024)
    ref_type: ReferenceTypeLiteral | None = None
    summary: str | None = None
    content_snippet: str | None = None
    tags: list[str] | None = None
    event_space_id: str | None = Field(default=None, max_length=128)


class ReferencePromoteRequest(GooglyBaseModel):
    title: str | None = Field(default=None, max_length=255)
    slug: str | None = Field(default=None, max_length=160)
    category: str = Field(default="Event Operations", max_length=80)
    evidence_tag: EvidenceTagLiteral = "draft"
    tags: list[str] | None = None
    event_space_id: str | None = Field(default=None, max_length=128)


class ReferencePromoteResponse(GooglyBaseModel):
    reference: ReferenceOut
    kb_document: KbDocOut


# --- Memories ---


class MemoryOut(GooglyBaseModel):
    id: str
    scope: str
    owner_id: str | None = None
    category: str
    content: str
    source_chat_id: str | None = None
    event_space_id: str | None = None
    pinned: bool
    created_at: datetime
    updated_at: datetime


class MemoryListOut(GooglyBaseModel):
    items: list[MemoryOut]
    total: int


class MemoryCreateRequest(GooglyBaseModel):
    scope: MemoryScopeLiteral = "user"
    category: str = Field(default="general", max_length=64)
    content: str = Field(min_length=1)
    source_chat_id: str | None = None
    event_space_id: str | None = Field(default=None, max_length=128)
    pinned: bool = False


class MemoryUpdateRequest(GooglyBaseModel):
    category: str | None = Field(default=None, max_length=64)
    content: str | None = Field(default=None, min_length=1)
    event_space_id: str | None = Field(default=None, max_length=128)
    pinned: bool | None = None


class MemoryPromoteRequest(GooglyBaseModel):
    category: str | None = Field(default=None, max_length=64)
    event_space_id: str | None = Field(default=None, max_length=128)
    pinned: bool = True


KbDocumentOut = KbDocOut
