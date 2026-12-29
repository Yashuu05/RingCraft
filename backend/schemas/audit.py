"""AuditLog and ExecutionArtifact Pydantic v2 contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from backend.domain.enums import (
    ArtifactType,
    AuditEventType,
    AuditSeverity,
    VerificationStatus,
)


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str | None
    profile_id: str | None
    step_execution_id: str | None
    event_type: AuditEventType
    severity: AuditSeverity
    sequence_number: int
    message: str
    structured_metadata: dict[str, Any]
    request_id: str | None
    created_at: datetime


class ExecutionArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workflow_run_id: str
    step_execution_id: str | None
    artifact_type: ArtifactType
    display_name: str
    content_type: str
    size_bytes: int
    checksum: str
    verification_status: VerificationStatus
    created_at: datetime
