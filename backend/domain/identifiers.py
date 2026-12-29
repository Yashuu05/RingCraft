"""Portable UUID and UTC timestamp helpers for SQLite + SQLAlchemy 2.x."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone


def new_uuid() -> str:
    """Generate a canonical lowercase 36-char UUID4 string portable across SQLite and SQL engines."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive datetimes read back from SQLite to UTC-aware datetimes."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
