"""Append-only AuditLog repository (no update or delete operations exposed)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.domain.enums import AuditEventType, AuditSeverity
from backend.domain.identifiers import new_uuid
from backend.models.audit_log import AuditLog


class AuditLogRepository:
    """
    Application-level append-only audit log repository.
    Note: SQLite does not provide cryptographic tamper-proofing against direct DB file edits.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def _next_sequence(self, workflow_run_id: str | None) -> int:
        if workflow_run_id is None:
            stmt = select(func.max(AuditLog.sequence_number)).where(AuditLog.workflow_run_id.is_(None))
        else:
            stmt = select(func.max(AuditLog.sequence_number)).where(
                AuditLog.workflow_run_id == workflow_run_id
            )
        return (self.session.scalar(stmt) or 0) + 1

    def append(
        self,
        *,
        event_type: AuditEventType,
        message: str,
        severity: AuditSeverity = AuditSeverity.INFO,
        workflow_run_id: str | None = None,
        profile_id: str | None = None,
        step_execution_id: str | None = None,
        structured_metadata: dict | None = None,
        request_id: str | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            id=new_uuid(),
            workflow_run_id=workflow_run_id,
            profile_id=profile_id,
            step_execution_id=step_execution_id,
            event_type=event_type.value,
            severity=severity.value,
            sequence_number=self._next_sequence(workflow_run_id),
            message=message,
            structured_metadata=structured_metadata or {},
            request_id=request_id,
        )
        self.session.add(entry)
        self.session.flush()
        return entry

    def list_by_run(self, workflow_run_id: str, *, limit: int = 200, offset: int = 0) -> list[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.workflow_run_id == workflow_run_id)
            .order_by(AuditLog.sequence_number.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(stmt))
