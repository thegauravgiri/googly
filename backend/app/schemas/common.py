from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GooglyBaseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class HealthOut(GooglyBaseModel):
    status: str = "ok"
    version: str = "0.1.0"
    database: str
    default_model: str
    antigravity_available: bool = False


class ErrorOut(GooglyBaseModel):
    detail: str
    code: str | None = None


class ModelSpecOut(GooglyBaseModel):
    id: str
    label: str
    tier: str
    description: str


class ModelsListOut(GooglyBaseModel):
    items: list[ModelSpecOut]
    default_model: str
    prohibited_prefixes: list[str] = Field(default_factory=lambda: ["gemini-2.5"])


class SearchKbHit(GooglyBaseModel):
    id: str
    slug: str
    title: str
    category: str
    evidence_tag: str
    status: str
    event_space_id: str | None = None


class SearchSkillHit(GooglyBaseModel):
    id: str
    slug: str
    name: str
    description: str
    role_tags: list[str] = Field(default_factory=list)
    event_space_id: str | None = None


class SearchChatHit(GooglyBaseModel):
    id: str
    title: str
    share_mode: str
    event_space_id: str | None = None
    updated_at: datetime


class SearchReferenceHit(GooglyBaseModel):
    id: str
    title: str
    url: str | None = None
    ref_type: str
    event_space_id: str | None = None


class SearchDesignHit(GooglyBaseModel):
    id: str
    title: str
    template_id: str
    aspect_ratio: str


class SearchMemoryHit(GooglyBaseModel):
    id: str
    scope: str
    category: str
    content: str
    pinned: bool
    event_space_id: str | None = None


class SearchOut(GooglyBaseModel):
    kb: list[SearchKbHit] = Field(default_factory=list)
    skills: list[SearchSkillHit] = Field(default_factory=list)
    chats: list[SearchChatHit] = Field(default_factory=list)
    references: list[SearchReferenceHit] = Field(default_factory=list)
    designs: list[SearchDesignHit] = Field(default_factory=list)
    memories: list[SearchMemoryHit] = Field(default_factory=list)
    extra: dict[str, Any] | None = Field(default=None, exclude=True)
