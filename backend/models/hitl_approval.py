"""HITLApproval ORM model bound to exact action fingerprint and plan hash."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.enums import HITLApprovalStatus, RiskLevel
from backend.domain.identifiers import utc_now
from backend.models.base import Base, UTCDateTime, UUIDPK


class HITLApproval(Base):
    __tablename__ = "hitl_approvals"
    __table_args__ = (
        CheckConstraint(
            "approval_type IN ('PLAN_APPROVAL', 'DESTRUCTIVE_ACTION', 'OVERWRITE_ACTION', 'EXTERNAL_COMMUNICATION')",
            name="ck_hitl_approvals_type",
        ),
        CheckConstraint(
            "risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')",
            name="ck_hitl_approvals_risk",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXPIRED', 'CANCELLED')",
            name="ck_hitl_approvals_status",
        ),
        Index("ix_hitl_approvals_run_status", "workflow_run_id", "status"),
        Index("ix_hitl_approvals_profile_status", "profile_id", "status"),
    )

    id: Mapped[UUIDPK]
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="RESTRICT"), nullable=False
    )
    step_execution_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("step_executions.id", ondelete="RESTRICT"), nullable=True
    )
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    approval_type: Mapped[str] = mapped_column(String(48), nullable=False)
    action_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    plan_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    request_summary: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), default=RiskLevel.HIGH.value, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=HITLApprovalStatus.PENDING.value, nullable=False
    )
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
