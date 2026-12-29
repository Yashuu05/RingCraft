"""Shared SQLAlchemy 2.x base, portable UUID/UTC types, and timestamp mixins."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from sqlalchemy import DateTime, String, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database import Base
from backend.domain.identifiers import new_uuid, utc_now


class UTCDateTime(TypeDecorator):
    """Store timestamps in UTC and normalize naive SQLite datetimes back to UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


UUIDPK = Annotated[str, mapped_column(String(36), primary_key=True, default=new_uuid)]
UUIDFK = Annotated[str, mapped_column(String(36), nullable=False)]


class TimestampMixin:
    """UTC created_at and updated_at columns."""

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utc_now, onupdate=utc_now, nullable=False
    )


__all__ = ["Base", "TimestampMixin", "UTCDateTime", "UUIDFK", "UUIDPK"]
