"""Repository for local profile-scoped PermissionGrant records."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domain.enums import PermissionGrantStatus, PermissionOperation
from backend.domain.exceptions import CrossProfileMismatchError, EntityNotFoundError
from backend.domain.hashing import compute_grant_fingerprint
from backend.domain.identifiers import new_uuid, utc_now
from backend.domain.transitions import PERMISSION_GRANT_TRANSITIONS, validate_transition
from backend.models.execution_plan import ExecutionPlan
from backend.models.permission_grant import PermissionGrant


class PermissionGrantRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_grant_record(
        self,
        *,
        profile_id: str,
        workflow_version_id: str,
        resource_reference: str,
        operation: PermissionOperation,
        scope: str,
        execution_plan_id: str | None = None,
        status: PermissionGrantStatus = PermissionGrantStatus.PENDING,
        expires_at: datetime | None = None,
    ) -> PermissionGrant:
        if execution_plan_id is not None:
            plan = self.session.get(ExecutionPlan, execution_plan_id)
            if plan is None:
                raise EntityNotFoundError(f"ExecutionPlan '{execution_plan_id}' not found.")
            if plan.profile_id != profile_id or plan.workflow_version_id != workflow_version_id:
                raise CrossProfileMismatchError(
                    "PermissionGrant profile_id/workflow_version_id must match ExecutionPlan."
                )

        fingerprint = compute_grant_fingerprint(
            profile_id=profile_id,
            workflow_version_id=workflow_version_id,
            execution_plan_id=execution_plan_id,
            resource_reference=resource_reference,
            operation=operation.value,
            scope=scope,
        )

        grant = PermissionGrant(
            id=new_uuid(),
            profile_id=profile_id,
            workflow_version_id=workflow_version_id,
            execution_plan_id=execution_plan_id,
            resource_reference=resource_reference,
            operation=operation.value,
            scope=scope,
            status=status.value,
            grant_fingerprint=fingerprint,
            granted_at=utc_now() if status == PermissionGrantStatus.GRANTED else None,
            expires_at=expires_at,
        )
        self.session.add(grant)
        self.session.flush()
        return grant

    def get_by_id(self, grant_id: str) -> PermissionGrant | None:
        return self.session.get(PermissionGrant, grant_id)

    def transition_status(self, grant_id: str, target: PermissionGrantStatus) -> PermissionGrant:
        grant = self.get_by_id(grant_id)
        if grant is None:
            raise EntityNotFoundError(f"PermissionGrant '{grant_id}' not found.")
        current = PermissionGrantStatus(grant.status)
        validated = validate_transition("PermissionGrant", current, target, PERMISSION_GRANT_TRANSITIONS)
        grant.status = validated.value
        now = utc_now()
        if validated == PermissionGrantStatus.GRANTED and grant.granted_at is None:
            grant.granted_at = now
        elif validated == PermissionGrantStatus.REVOKED and grant.revoked_at is None:
            grant.revoked_at = now
        self.session.flush()
        return grant

    def list_by_profile_and_version(self, profile_id: str, workflow_version_id: str) -> list[PermissionGrant]:
        stmt = select(PermissionGrant).where(
            PermissionGrant.profile_id == profile_id,
            PermissionGrant.workflow_version_id == workflow_version_id,
        )
        return list(self.session.scalars(stmt))
