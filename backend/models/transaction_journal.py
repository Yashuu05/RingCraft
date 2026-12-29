"""TransactionJournalEntry metadata ORM model (actual execution deferred to Phase 06)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.domain.enums import TransactionJournalStatus
from backend.domain.identifiers import utc_now
from backend.models.base import Base, UTCDateTime, UUIDPK


class TransactionJournalEntry(Base):
    __tablename__ = "transaction_journal_entries"
    __table_args__ = (
        UniqueConstraint("workflow_run_id", "sequence_number", name="uq_tx_journal_run_seq"),
        CheckConstraint("sequence_number >= 1", name="ck_tx_journal_seq_pos"),
        CheckConstraint(
            "status IN ('PREPARED', 'APPLIED', 'FAILED', 'REVERTED', 'REVERT_FAILED')",
            name="ck_tx_journal_status",
        ),
    )

    id: Mapped[UUIDPK]
    workflow_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workflow_runs.id", ondelete="RESTRICT"), nullable=False
    )
    step_execution_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("step_executions.id", ondelete="RESTRICT"), nullable=True
    )
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    operation_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=TransactionJournalStatus.PREPARED.value, nullable=False
    )
    source_reference: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    destination_reference: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    precondition_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    postcondition_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, nullable=False)
    applied_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    reverted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
