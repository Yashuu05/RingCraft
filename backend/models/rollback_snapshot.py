"""RollbackSnapshot metadata ORM model (actual filesystem snapshots deferred to Phase 06)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.enums import RollbackSnapshotStatus, SnapshotType
from backend.domain.identifiers import utc_now
from backend.models.base import Base, UTCDateTime, UUIDPK


class RollbackSnapshot(Base):
    __tablename__ = "rollback_snapshots"
    __table_args__ = (
        CheckConstraint(
            "snapshot_type IN ('PRE_MUTATION_BACKUP', 'EXISTENCE_MARKER', 'NON_REVERSIBLE')",
            name="ck_rollback_snapshots_type",
        ),
        CheckConstraint(
            "status IN ('CAPTURED', 'RESTORED', 'RESTORE_FAILED', 'NON_REVERSIBLE')",
            name="ck_rollback_snapshots_status",
        ),
        Index("ix_rollback_snapshots_run_id", "workflow_run_id"),
    )

    id: Mapped[UUIDPK]
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="RESTRICT"), nullable=False
    )
    journal_entry_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("transaction_journal_entries.id", ondelete="RESTRICT"), nullable=False
    )
    resource_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    snapshot_type: Mapped[str] = mapped_column(
        String(32), default=SnapshotType.PRE_MUTATION_BACKUP.value, nullable=False
    )
    storage_reference: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    original_checksum: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    snapshot_checksum: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    original_existed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=RollbackSnapshotStatus.CAPTURED.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    restored_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
