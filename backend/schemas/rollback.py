"""TransactionJournalEntry and RollbackSnapshot metadata Pydantic v2 contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from backend.domain.enums import (
    RollbackSnapshotStatus,
    SnapshotType,
    TransactionJournalStatus,
)


class TransactionJournalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    step_execution_id: str | None
    operation_type: str
    operation_fingerprint: str
    sequence_number: int
    status: TransactionJournalStatus
    source_reference: str
    destination_reference: str
    precondition_metadata: dict[str, Any]
    postcondition_metadata: dict[str, Any]
    created_at: datetime
    applied_at: datetime | None
    reverted_at: datetime | None


class RollbackSnapshotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    journal_entry_id: str
    resource_reference: str
    snapshot_type: SnapshotType
    original_checksum: str
    snapshot_checksum: str
    original_existed: bool
    status: RollbackSnapshotStatus
    created_at: datetime
    restored_at: datetime | None
