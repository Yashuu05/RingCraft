"""ExecutionArtifact metadata ORM model."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.enums import VerificationStatus
from backend.domain.identifiers import utc_now
from backend.models.base import Base, UTCDateTime, UUIDPK


class ExecutionArtifact(Base):
    __tablename__ = "execution_artifacts"
    __table_args__ = (
        CheckConstraint("size_bytes >= 0", name="ck_exec_artifacts_size"),
        CheckConstraint(
            "artifact_type IN ('SUBMISSION_ZIP', 'REPORT_MARKDOWN', 'DOCUMENT', 'VERIFICATION_EVIDENCE', 'OTHER')",
            name="ck_exec_artifacts_type",
        ),
        CheckConstraint(
            "verification_status IN ('UNVERIFIED', 'VERIFIED', 'FAILED', 'NOT_APPLICABLE')",
            name="ck_exec_artifacts_verification",
        ),
        Index("ix_exec_artifacts_run_id", "workflow_run_id"),
    )

    id: Mapped[UUIDPK]
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="RESTRICT"), nullable=False
    )
    step_execution_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("step_executions.id", ondelete="RESTRICT"), nullable=True
    )
    artifact_type: Mapped[str] = mapped_column(String(48), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    storage_reference: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream", nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default=VerificationStatus.UNVERIFIED.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
