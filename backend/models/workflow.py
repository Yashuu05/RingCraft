"""WorkflowDefinition ORM model representing reusable workflow intent."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.domain.enums import WorkflowSource, WorkflowStatus
from backend.models.base import Base, TimestampMixin, UTCDateTime, UUIDPK


class WorkflowDefinition(TimestampMixin, Base):
    __tablename__ = "workflow_definitions"
    __table_args__ = (
        CheckConstraint(
            "source IN ('USER_CREATED', 'IMPORTED', 'TEMPLATE')",
            name="ck_workflow_defs_source",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')",
            name="ck_workflow_defs_status",
        ),
        Index("ix_workflow_defs_owner_status", "owner_profile_id", "status"),
    )

    id: Mapped[UUIDPK]
    owner_profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="general", nullable=False)
    source: Mapped[str] = mapped_column(String(32), default=WorkflowSource.USER_CREATED.value, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=WorkflowStatus.DRAFT.value, nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    owner_profile = relationship("UserProfile", back_populates="workflows")
    versions = relationship("WorkflowVersion", back_populates="workflow", order_by="WorkflowVersion.version_number")
