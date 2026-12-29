"""Repository for ExecutionArtifact metadata."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domain.enums import ArtifactType, VerificationStatus
from backend.domain.identifiers import new_uuid
from backend.models.execution_artifact import ExecutionArtifact


class ExecutionArtifactRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record_metadata(
        self,
        *,
        workflow_run_id: str,
        artifact_type: ArtifactType,
        display_name: str,
        storage_reference: str,
        content_type: str = "application/octet-stream",
        size_bytes: int = 0,
        checksum: str = "",
        step_execution_id: str | None = None,
        verification_status: VerificationStatus = VerificationStatus.UNVERIFIED,
    ) -> ExecutionArtifact:
        artifact = ExecutionArtifact(
            id=new_uuid(),
            workflow_run_id=workflow_run_id,
            step_execution_id=step_execution_id,
            artifact_type=artifact_type.value,
            display_name=display_name,
            storage_reference=storage_reference,
            content_type=content_type,
            size_bytes=size_bytes,
            checksum=checksum,
            verification_status=verification_status.value,
        )
        self.session.add(artifact)
        self.session.flush()
        return artifact

    def list_by_run(self, workflow_run_id: str) -> list[ExecutionArtifact]:
        stmt = (
            select(ExecutionArtifact)
            .where(ExecutionArtifact.workflow_run_id == workflow_run_id)
            .order_by(ExecutionArtifact.created_at.asc())
        )
        return list(self.session.scalars(stmt))
