from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._helpers import new_uuid, utcnow


class EventSpace(Base):
    __tablename__ = "event_spaces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    slug: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    event_dates: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    venue: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    brand_guidelines_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    accent_color: Mapped[str] = mapped_column(String(32), nullable=False, default="#1a73e8")
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", index=True
    )
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
