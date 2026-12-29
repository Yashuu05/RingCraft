"""Local UserProfile ORM model (personalisation and ownership, not cloud auth)."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.domain.enums import ProfileStatus
from backend.models.base import Base, TimestampMixin, UUIDPK


class UserProfile(TimestampMixin, Base):
    __tablename__ = "user_profiles"
    __table_args__ = (
        UniqueConstraint("firebase_uid", name="uq_user_profiles_firebase_uid"),
        CheckConstraint("status IN ('ACTIVE', 'DISABLED')", name="ck_user_profiles_status"),
    )

    id: Mapped[UUIDPK]
    firebase_uid: Mapped[str | None] = mapped_column(String(128), nullable=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    preferences_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=ProfileStatus.ACTIVE.value, nullable=False)

    environment_bindings = relationship("EnvironmentBinding", back_populates="profile")
    workflows = relationship("WorkflowDefinition", back_populates="owner_profile")
