"""ExecutionPlan and ExecutionPlanStep ORM models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.domain.enums import ExecutionPlanStatus, RiskLevel
from backend.domain.identifiers import utc_now
from backend.models.base import Base, UTCDateTime, UUIDPK


class ExecutionPlan(Base):
    __tablename__ = "execution_plans"
    __table_args__ = (
        UniqueConstraint("workflow_version_id", "profile_id", "plan_revision", name="uq_exec_plans_ver_prof_rev"),
        CheckConstraint("plan_revision >= 1", name="ck_exec_plans_rev_pos"),
        CheckConstraint(
            "status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'SUPERSEDED', 'EXPIRED')",
            name="ck_exec_plans_status",
        ),
        Index("ix_exec_plans_plan_hash", "plan_hash"),
        Index("ix_exec_plans_profile_status", "profile_id", "status"),
    )

    id: Mapped[UUIDPK]
    workflow_version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_versions.id", ondelete="RESTRICT"), nullable=False
    )
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    plan_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    environment_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    plan_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=ExecutionPlanStatus.DRAFT.value, nullable=False
    )
    required_permissions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    expected_outputs: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    superseded_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    steps = relationship(
        "ExecutionPlanStep",
        back_populates="execution_plan",
        order_by="ExecutionPlanStep.sequence_number",
        lazy="selectin",
    )


class ExecutionPlanStep(Base):
    __tablename__ = "execution_plan_steps"
    __table_args__ = (
        UniqueConstraint("execution_plan_id", "step_key", name="uq_plan_steps_plan_key"),
        UniqueConstraint("execution_plan_id", "sequence_number", name="uq_plan_steps_plan_seq"),
        CheckConstraint("sequence_number >= 1", name="ck_plan_steps_seq_pos"),
        CheckConstraint("risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')", name="ck_plan_steps_risk"),
    )

    id: Mapped[UUIDPK]
    execution_plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("execution_plans.id", ondelete="RESTRICT"), nullable=False
    )
    step_key: Mapped[str] = mapped_column(String(80), nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    parameters: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    resource_references: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    dependency_keys: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    reasoning_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), default=RiskLevel.LOW.value, nullable=False)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expected_postconditions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    execution_plan = relationship("ExecutionPlan", back_populates="steps")
