"""Repositories for TransactionJournalEntry and RollbackSnapshot metadata."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.domain.enums import (
    RollbackSnapshotStatus,
    SnapshotType,
    TransactionJournalStatus,
)
from backend.domain.identifiers import new_uuid
from backend.models.rollback_snapshot import RollbackSnapshot
from backend.models.transaction_journal import TransactionJournalEntry


class TransactionJournalRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _next_sequence(self, workflow_run_id: str) -> int:
        stmt = select(func.max(TransactionJournalEntry.sequence_number)).where(
            TransactionJournalEntry.workflow_run_id == workflow_run_id
        )
        return (self.session.scalar(stmt) or 0) + 1

    def create_entry(
        self,
        *,
        workflow_run_id: str,
        operation_type: str,
        operation_fingerprint: str,
        step_execution_id: str | None = None,
        source_reference: str = "",
        destination_reference: str = "",
        precondition_metadata: dict | None = None,
        postcondition_metadata: dict | None = None,
        status: TransactionJournalStatus = TransactionJournalStatus.PREPARED,
    ) -> TransactionJournalEntry:
        entry = TransactionJournalEntry(
            id=new_uuid(),
            workflow_run_id=workflow_run_id,
            step_execution_id=step_execution_id,
            operation_type=operation_type,
            operation_fingerprint=operation_fingerprint,
            sequence_number=self._next_sequence(workflow_run_id),
            status=status.value,
            source_reference=source_reference,
            destination_reference=destination_reference,
            precondition_metadata=precondition_metadata or {},
            postcondition_metadata=postcondition_metadata or {},
        )
        self.session.add(entry)
        self.session.flush()
        return entry

    def list_by_run(self, workflow_run_id: str) -> list[TransactionJournalEntry]:
        stmt = (
            select(TransactionJournalEntry)
            .where(TransactionJournalEntry.workflow_run_id == workflow_run_id)
            .order_by(TransactionJournalEntry.sequence_number.asc())
        )
        return list(self.session.scalars(stmt))


class RollbackSnapshotRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_snapshot_metadata(
        self,
        *,
        workflow_run_id: str,
        journal_entry_id: str,
        resource_reference: str,
        snapshot_type: SnapshotType = SnapshotType.PRE_MUTATION_BACKUP,
        storage_reference: str = "",
        original_checksum: str = "",
        snapshot_checksum: str = "",
        original_existed: bool = True,
        status: RollbackSnapshotStatus = RollbackSnapshotStatus.CAPTURED,
    ) -> RollbackSnapshot:
        snap = RollbackSnapshot(
            id=new_uuid(),
            workflow_run_id=workflow_run_id,
            journal_entry_id=journal_entry_id,
            resource_reference=resource_reference,
            snapshot_type=snapshot_type.value,
            storage_reference=storage_reference,
            original_checksum=original_checksum,
            snapshot_checksum=snapshot_checksum,
            original_existed=original_existed,
            status=status.value,
        )
        self.session.add(snap)
        self.session.flush()
        return snap

    def list_by_run(self, workflow_run_id: str) -> list[RollbackSnapshot]:
        stmt = (
            select(RollbackSnapshot)
            .where(RollbackSnapshot.workflow_run_id == workflow_run_id)
            .order_by(RollbackSnapshot.created_at.asc())
        )
        return list(self.session.scalars(stmt))
