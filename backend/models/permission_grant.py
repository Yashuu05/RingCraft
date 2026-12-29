"""PermissionGrant ORM model representing explicit local user consent."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.enums import PermissionGrantStatus
from backend.domain.identifiers import utc_now
from backend.models.base import Base, UTCDateTime, UUIDPK


class PermissionGrant(Base):
    __tablename__ = "permission_grants"
    __table_args__ = (
        CheckConstraint(
            "operation IN ('READ', 'CREATE', 'WRITE', 'COPY', 'MOVE', 'RENAME', 'DELETE', 'ARCHIVE', 'APPLICATION_ACTION')",
            name="ck_permission_grants_operation",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'GRANTED', 'DENIED', 'REVOKED', 'EXPIRED')",
            name="ck_permission_grants_status",
        ),
        Index("ix_permission_grants_profile_version", "profile_id", "workflow_version_id"),
        Index("ix_permission_grants_fingerprint", "grant_fingerprint"),
    )

    id: Mapped[UUIDPK]
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    workflow_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_versions.id", ondelete="RESTRICT"), nullable=False
    )
    execution_plan_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("execution_plans.id", ondelete="RESTRICT"), nullable=True
    )
    resource_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    operation: Mapped[str] = mapped_column(String(32), nullable=False)
    scope: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=PermissionGrantStatus.PENDING.value, nullable=False
    )
    grant_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    granted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
