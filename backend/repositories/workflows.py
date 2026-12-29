"""Repositories for WorkflowDefinition, WorkflowVersion, and WorkflowPackage."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.domain.enums import PackageValidationStatus, WorkflowSource, WorkflowStatus
from backend.domain.exceptions import DuplicateEntityError, EntityNotFoundError
from backend.domain.hashing import compute_workflow_version_hash
from backend.domain.identifiers import new_uuid, utc_now
from backend.domain.transitions import WORKFLOW_TRANSITIONS, validate_transition
from backend.models.workflow import WorkflowDefinition
from backend.models.workflow_package import WorkflowPackage
from backend.models.workflow_version import WorkflowVersion


class WorkflowRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(
        self,
        *,
        owner_profile_id: str,
        name: str,
        description: str = "",
        category: str = "general",
        source: WorkflowSource = WorkflowSource.USER_CREATED,
        status: WorkflowStatus = WorkflowStatus.DRAFT,
    ) -> WorkflowDefinition:
        wf = WorkflowDefinition(
            id=new_uuid(),
            owner_profile_id=owner_profile_id,
            name=name,
            description=description,
            category=category,
            source=source.value,
            status=status.value,
        )
        self.session.add(wf)
        self.session.flush()
        return wf

    def get_by_id(self, workflow_id: str) -> WorkflowDefinition | None:
        return self.session.get(WorkflowDefinition, workflow_id)

    def require_by_id(self, workflow_id: str) -> WorkflowDefinition:
        wf = self.get_by_id(workflow_id)
        if wf is None:
            raise EntityNotFoundError(f"WorkflowDefinition '{workflow_id}' not found.")
        return wf

    def list_by_owner(self, owner_profile_id: str, *, limit: int = 50, offset: int = 0) -> list[WorkflowDefinition]:
        stmt = (
            select(WorkflowDefinition)
            .where(WorkflowDefinition.owner_profile_id == owner_profile_id)
            .order_by(WorkflowDefinition.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(stmt))

    def transition_status(self, workflow_id: str, target: WorkflowStatus) -> WorkflowDefinition:
        wf = self.require_by_id(workflow_id)
        current = WorkflowStatus(wf.status)
        validated = validate_transition("WorkflowDefinition", current, target, WORKFLOW_TRANSITIONS)
        wf.status = validated.value
        if validated == WorkflowStatus.ARCHIVED and wf.archived_at is None:
            wf.archived_at = utc_now()
        self.session.flush()
        return wf


class WorkflowVersionRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def next_version_number(self, workflow_id: str) -> int:
        stmt = select(func.max(WorkflowVersion.version_number)).where(
            WorkflowVersion.workflow_id == workflow_id
        )
        current_max = self.session.scalar(stmt)
        return (current_max or 0) + 1

    def create_version(
        self,
        *,
        workflow_id: str,
        created_by_profile_id: str,
        version_number: int,
        schema_version: str,
        goal_template: str,
        workflow_definition: dict,
        input_schema: dict | None = None,
        output_schema: dict | None = None,
        permission_manifest: dict | None = None,
        supported_languages: list[str] | None = None,
    ) -> WorkflowVersion:
        in_schema = input_schema or {}
        out_schema = output_schema or {}
        manifest = permission_manifest or {}
        langs = supported_languages or ["en"]

        content_hash = compute_workflow_version_hash(
            schema_version=schema_version,
            version_number=version_number,
            goal_template=goal_template,
            workflow_definition=workflow_definition,
            input_schema=in_schema,
            output_schema=out_schema,
            permission_manifest=manifest,
            supported_languages=langs,
        )

        ver = WorkflowVersion(
            id=new_uuid(),
            workflow_id=workflow_id,
            version_number=version_number,
            schema_version=schema_version,
            goal_template=goal_template,
            workflow_definition=workflow_definition,
            input_schema=in_schema,
            output_schema=out_schema,
            permission_manifest=manifest,
            supported_languages=langs,
            content_hash=content_hash,
            created_by_profile_id=created_by_profile_id,
        )
        self.session.add(ver)
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise DuplicateEntityError(
                f"Version {version_number} already exists for workflow '{workflow_id}'."
            ) from exc
        return ver

    def get_version(self, version_id: str) -> WorkflowVersion | None:
        return self.session.get(WorkflowVersion, version_id)

    def require_version(self, version_id: str) -> WorkflowVersion:
        ver = self.get_version(version_id)
        if ver is None:
            raise EntityNotFoundError(f"WorkflowVersion '{version_id}' not found.")
        return ver

    def list_versions(self, workflow_id: str) -> list[WorkflowVersion]:
        stmt = (
            select(WorkflowVersion)
            .where(WorkflowVersion.workflow_id == workflow_id)
            .order_by(WorkflowVersion.version_number.asc())
        )
        return list(self.session.scalars(stmt))

    def get_latest_version(self, workflow_id: str) -> WorkflowVersion | None:
        stmt = (
            select(WorkflowVersion)
            .where(WorkflowVersion.workflow_id == workflow_id)
            .order_by(WorkflowVersion.version_number.desc())
            .limit(1)
        )
        return self.session.scalar(stmt)


class WorkflowPackageRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_metadata(
        self,
        *,
        workflow_version_id: str,
        package_name: str,
        package_checksum: str,
        package_size_bytes: int = 0,
        package_format: str = "ringcraft_internal",
        package_schema_version: str = "1.0.0",
        storage_reference: str = "",
        source_type: str = "LOCAL",
        validation_status: PackageValidationStatus = PackageValidationStatus.PENDING_VALIDATION,
    ) -> WorkflowPackage:
        pkg = WorkflowPackage(
            id=new_uuid(),
            workflow_version_id=workflow_version_id,
            package_schema_version=package_schema_version,
            package_name=package_name,
            package_format=package_format,
            package_checksum=package_checksum,
            package_size_bytes=package_size_bytes,
            storage_reference=storage_reference,
            source_type=source_type,
            validation_status=validation_status.value,
        )
        self.session.add(pkg)
        self.session.flush()
        return pkg

    def list_by_version(self, workflow_version_id: str) -> list[WorkflowPackage]:
        stmt = select(WorkflowPackage).where(
            WorkflowPackage.workflow_version_id == workflow_version_id
        )
        return list(self.session.scalars(stmt))
