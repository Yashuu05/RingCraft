"""Repositories for TransactionJournalEntry and RollbackSnapshot."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.domain.enums import (
    RollbackSnapshotStatus,
    SnapshotType,
    TransactionJournalStatus,
)
from backend.domain.exceptions import EntityNotFoundError
from backend.domain.identifiers import new_uuid, utc_now
from backend.domain.transitions import (
    ROLLBACK_SNAPSHOT_TRANSITIONS,
    TRANSACTION_JOURNAL_TRANSITIONS,
    validate_transition,
)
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

    def get_by_id(self, entry_id: str) -> TransactionJournalEntry | None:
        return self.session.get(TransactionJournalEntry, entry_id)

    def transition_status(
        self,
        entry_id: str,
        target: TransactionJournalStatus,
        *,
        postcondition_metadata: dict | None = None,
    ) -> TransactionJournalEntry:
        entry = self.get_by_id(entry_id)
        if entry is None:
            raise EntityNotFoundError(f"TransactionJournalEntry '{entry_id}' not found.")
        current = TransactionJournalStatus(entry.status)
        validated = validate_transition(
            "TransactionJournalEntry", current, target, TRANSACTION_JOURNAL_TRANSITIONS
        )
        entry.status = validated.value
        now = utc_now()
        if validated == TransactionJournalStatus.APPLIED and entry.applied_at is None:
            entry.applied_at = now
        elif validated == TransactionJournalStatus.REVERTED and entry.reverted_at is None:
            entry.reverted_at = now
        if postcondition_metadata is not None:
            entry.postcondition_metadata = postcondition_metadata
        self.session.flush()
        return entry

    def list_by_run(self, workflow_run_id: str) -> list[TransactionJournalEntry]:
        stmt = (
            select(TransactionJournalEntry)
            .where(TransactionJournalEntry.workflow_run_id == workflow_run_id)
            .order_by(TransactionJournalEntry.sequence_number.asc())
        )
        return list(self.session.scalars(stmt))

    def list_reversible_desc(self, workflow_run_id: str) -> list[TransactionJournalEntry]:
        stmt = (
            select(TransactionJournalEntry)
            .where(TransactionJournalEntry.workflow_run_id == workflow_run_id)
            .order_by(TransactionJournalEntry.sequence_number.desc())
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

    def get_by_journal_entry(self, journal_entry_id: str) -> list[RollbackSnapshot]:
        stmt = select(RollbackSnapshot).where(
            RollbackSnapshot.journal_entry_id == journal_entry_id
        )
        return list(self.session.scalars(stmt))

    def transition_status(
        self,
        snapshot_id: str,
        target: RollbackSnapshotStatus,
    ) -> RollbackSnapshot:
        snap = self.session.get(RollbackSnapshot, snapshot_id)
        if snap is None:
            raise EntityNotFoundError(f"RollbackSnapshot '{snapshot_id}' not found.")
        current = RollbackSnapshotStatus(snap.status)
        validated = validate_transition(
            "RollbackSnapshot", current, target, ROLLBACK_SNAPSHOT_TRANSITIONS
        )
        snap.status = validated.value
        if validated == RollbackSnapshotStatus.RESTORED and snap.restored_at is None:
            snap.restored_at = utc_now()
        self.session.flush()
        return snap

    def list_by_run(self, workflow_run_id: str) -> list[RollbackSnapshot]:
        stmt = (
            select(RollbackSnapshot)
            .where(RollbackSnapshot.workflow_run_id == workflow_run_id)
            .order_by(RollbackSnapshot.created_at.asc())
        )
        return list(self.session.scalars(stmt))
