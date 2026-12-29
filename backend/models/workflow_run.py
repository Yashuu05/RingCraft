"""WorkflowRun ORM model representing one execution attempt of an immutable ExecutionPlan."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.enums import WorkflowRunStatus
from backend.models.base import Base, TimestampMixin, UTCDateTime, UUIDPK


class WorkflowRun(TimestampMixin, Base):
    __tablename__ = "workflow_runs"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_workflow_runs_idempotency"),
        UniqueConstraint("thread_id", name="uq_workflow_runs_thread_id"),
        CheckConstraint(
            "status IN ('PENDING', 'RUNNING', 'AWAITING_APPROVAL', 'CANCELLATION_REQUESTED', "
            "'COMPLETED', 'COMPLETED_WITH_ERRORS', 'FAILED', 'CANCELLED', "
            "'ROLLBACK_PENDING', 'ROLLING_BACK', 'ROLLED_BACK', 'ROLLBACK_FAILED')",
            name="ck_workflow_runs_status",
        ),
        Index("ix_workflow_runs_profile_status", "profile_id", "status"),
        Index("ix_workflow_runs_plan_id", "execution_plan_id"),
    )

    id: Mapped[UUIDPK]
    workflow_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_versions.id", ondelete="RESTRICT"), nullable=False
    )
    execution_plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("execution_plans.id", ondelete="RESTRICT"), nullable=False
    )
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    thread_id: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=WorkflowRunStatus.PENDING.value, nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    plan_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    failure_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
