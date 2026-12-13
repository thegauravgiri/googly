from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import GooglyBaseModel

EventSpaceStatusLiteral = Literal["active", "archived"]


class EventSpaceOut(GooglyBaseModel):
    id: str
    slug: str
    name: str
    description: str = ""
    event_dates: str = ""
    venue: str = ""
    brand_guidelines_md: str = ""
    accent_color: str = "#1a73e8"
    status: str = "active"
    is_default: bool = False
    created_by_id: str | None = None
    kb_count: int = 0
    chat_count: int = 0
    memory_count: int = 0
    reference_count: int = 0
    created_at: datetime
    updated_at: datetime


class EventSpaceListOut(GooglyBaseModel):
    items: list[EventSpaceOut]
    total: int


class EventSpaceCreateRequest(GooglyBaseModel):
    name: str = Field(min_length=1, max_length=160)
    slug: str | None = Field(default=None, max_length=128)
    description: str = ""
    event_dates: str = Field(default="", max_length=160)
    venue: str = Field(default="", max_length=255)
    brand_guidelines_md: str = ""
    accent_color: str = Field(default="#1a73e8", max_length=32)
    status: EventSpaceStatusLiteral = "active"
    is_default: bool = False


class EventSpaceUpdateRequest(GooglyBaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None
    event_dates: str | None = Field(default=None, max_length=160)
    venue: str | None = Field(default=None, max_length=255)
    brand_guidelines_md: str | None = None
    accent_color: str | None = Field(default=None, max_length=32)
    status: EventSpaceStatusLiteral | None = None
    is_default: bool | None = None
