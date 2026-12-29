"""StepExecution ORM model tracking individual step execution attempts."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.enums import StepExecutionStatus, VerificationStatus
from backend.models.base import Base, UTCDateTime, UUIDPK


class StepExecution(Base):
    __tablename__ = "step_executions"
    __table_args__ = (
        UniqueConstraint(
            "workflow_run_id",
            "execution_plan_step_id",
            "attempt_number",
            name="uq_step_exec_run_step_attempt",
        ),
        UniqueConstraint("idempotency_key", name="uq_step_exec_idempotency"),
        CheckConstraint("attempt_number >= 1", name="ck_step_exec_attempt_pos"),
        CheckConstraint(
            "status IN ('PENDING', 'RUNNING', 'AWAITING_APPROVAL', 'SUCCEEDED', "
            "'FAILED', 'SKIPPED', 'BLOCKED', 'CANCELLED', 'ROLLED_BACK')",
            name="ck_step_exec_status",
        ),
        CheckConstraint(
            "verification_status IN ('UNVERIFIED', 'VERIFIED', 'FAILED', 'NOT_APPLICABLE')",
            name="ck_step_exec_verification",
        ),
        Index("ix_step_exec_run_id", "workflow_run_id"),
    )

    id: Mapped[UUIDPK]
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="RESTRICT"), nullable=False
    )
    execution_plan_step_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("execution_plan_steps.id", ondelete="RESTRICT"), nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=StepExecutionStatus.PENDING.value, nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default=VerificationStatus.UNVERIFIED.value, nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
