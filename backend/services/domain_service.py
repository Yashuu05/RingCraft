"""Minimal atomic domain services enforcing cross-entity invariants."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from backend.domain.enums import (
    AuditEventType,
    AuditSeverity,
    HITLApprovalStatus,
    WorkflowSource,
    WorkflowStatus,
)
from backend.models.execution_plan import ExecutionPlan
from backend.models.hitl_approval import HITLApproval
from backend.models.workflow import WorkflowDefinition
from backend.models.workflow_version import WorkflowVersion
from backend.repositories.approvals import HITLApprovalRepository
from backend.repositories.audit import AuditLogRepository
from backend.repositories.plans import ExecutionPlanRepository
from backend.repositories.profiles import UserProfileRepository
from backend.repositories.workflows import WorkflowRepository, WorkflowVersionRepository
from backend.schemas.execution_plan import ExecutionPlanCreate


class WorkflowDomainService:
    """Atomic cross-entity operations for workflows, plans, and HITL decisions."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.profiles = UserProfileRepository(session)
        self.workflows = WorkflowRepository(session)
        self.versions = WorkflowVersionRepository(session)
        self.plans = ExecutionPlanRepository(session)
        self.approvals = HITLApprovalRepository(session)
        self.audit = AuditLogRepository(session)

    def create_workflow_with_initial_version(
        self,
        *,
        owner_profile_id: str,
        name: str,
        description: str,
        category: str,
        source: WorkflowSource,
        schema_version: str,
        goal_template: str,
        workflow_definition: dict[str, Any],
        input_schema: dict[str, Any] | None = None,
        output_schema: dict[str, Any] | None = None,
        permission_manifest: dict[str, Any] | None = None,
        supported_languages: list[str] | None = None,
    ) -> tuple[WorkflowDefinition, WorkflowVersion]:
        """Atomically create a WorkflowDefinition, its v1 WorkflowVersion, and audit events."""
        self.profiles.require_by_id(owner_profile_id)
        wf = self.workflows.create(
            owner_profile_id=owner_profile_id,
            name=name,
            description=description,
            category=category,
            source=source,
            status=WorkflowStatus.DRAFT,
        )
        ver = self.versions.create_version(
            workflow_id=wf.id,
            created_by_profile_id=owner_profile_id,
            version_number=1,
            schema_version=schema_version,
            goal_template=goal_template,
            workflow_definition=workflow_definition,
            input_schema=input_schema,
            output_schema=output_schema,
            permission_manifest=permission_manifest,
            supported_languages=supported_languages,
        )
        self.audit.append(
            event_type=AuditEventType.WORKFLOW_CREATED,
            profile_id=owner_profile_id,
            message=f"Created workflow '{name}'.",
            structured_metadata={"workflow_id": wf.id},
        )
        self.audit.append(
            event_type=AuditEventType.WORKFLOW_VERSION_CREATED,
            profile_id=owner_profile_id,
            message=f"Created immutable version 1 for workflow '{name}'.",
            structured_metadata={"workflow_id": wf.id, "version_id": ver.id, "content_hash": ver.content_hash},
        )
        return wf, ver

    def create_validated_execution_plan(
        self,
        *,
        profile_id: str,
        payload: ExecutionPlanCreate,
    ) -> ExecutionPlan:
        """Validate DAG/dependencies via ExecutionPlanCreate and persist plan + steps atomically."""
        self.profiles.require_by_id(profile_id)
        self.versions.require_version(payload.workflow_version_id)
        steps_dicts = [step.model_dump() for step in payload.steps]
        plan = self.plans.create_plan(
            workflow_version_id=payload.workflow_version_id,
            profile_id=profile_id,
            environment_fingerprint=payload.environment_fingerprint,
            steps=steps_dicts,
            required_permissions=payload.required_permissions,
            expected_outputs=payload.expected_outputs,
            expires_at=payload.expires_at,
        )
        self.audit.append(
            event_type=AuditEventType.PLAN_CREATED,
            profile_id=profile_id,
            message=f"Created execution plan revision {plan.plan_revision}.",
            structured_metadata={"execution_plan_id": plan.id, "plan_hash": plan.plan_hash},
        )
        return plan

    def record_approval_decision_with_audit(
        self,
        *,
        approval_id: str,
        profile_id: str,
        decision: HITLApprovalStatus,
        decision_reason: str = "",
        request_id: str | None = None,
    ) -> HITLApproval:
        """Atomically record HITL decision (with CAS guard) and append audit event."""
        approval = self.approvals.record_decision(
            approval_id=approval_id,
            profile_id=profile_id,
            decision=decision,
            decision_reason=decision_reason,
        )
        self.audit.append(
            event_type=AuditEventType.APPROVAL_DECIDED,
            severity=AuditSeverity.INFO if decision == HITLApprovalStatus.APPROVED else AuditSeverity.WARNING,
            workflow_run_id=approval.workflow_run_id,
            profile_id=profile_id,
            step_execution_id=approval.step_execution_id,
            message=f"HITL approval '{approval.id}' marked {decision.value}.",
            structured_metadata={"approval_id": approval.id, "plan_hash": approval.plan_hash},
            request_id=request_id,
        )
        return approval
