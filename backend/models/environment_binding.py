"""EnvironmentBinding ORM model mapping symbolic resource keys to local references."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.domain.enums import BindingVerificationStatus
from backend.models.base import Base, TimestampMixin, UTCDateTime, UUIDPK


class EnvironmentBinding(TimestampMixin, Base):
    __tablename__ = "environment_bindings"
    __table_args__ = (
        UniqueConstraint("profile_id", "binding_key", name="uq_env_bindings_profile_key"),
        CheckConstraint(
            "resource_type IN ('DIRECTORY', 'FILE', 'APPLICATION', 'OTHER')",
            name="ck_env_bindings_resource_type",
        ),
        CheckConstraint(
            "verification_status IN ('UNVERIFIED', 'VERIFIED', 'MISSING', 'INVALID')",
            name="ck_env_bindings_verification_status",
        ),
        Index("ix_env_bindings_profile_id", "profile_id"),
    )

    id: Mapped[UUIDPK]
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    binding_key: Mapped[str] = mapped_column(String(120), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    local_reference: Mapped[str] = mapped_column(String(512), nullable=False)
    display_label: Mapped[str] = mapped_column(String(160), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default=BindingVerificationStatus.UNVERIFIED.value, nullable=False
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    profile = relationship("UserProfile", back_populates="environment_bindings")
