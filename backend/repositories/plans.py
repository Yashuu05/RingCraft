"""Repository for ExecutionPlan and ExecutionPlanStep."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.domain.enums import ExecutionPlanStatus
from backend.domain.exceptions import EntityNotFoundError, ImmutableEntityError
from backend.domain.hashing import compute_execution_plan_hash
from backend.domain.identifiers import new_uuid, utc_now
from backend.domain.transitions import EXECUTION_PLAN_TRANSITIONS, validate_transition
from backend.models.execution_plan import ExecutionPlan, ExecutionPlanStep


class ExecutionPlanRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def next_revision(self, workflow_version_id: str, profile_id: str) -> int:
        stmt = select(func.max(ExecutionPlan.plan_revision)).where(
            ExecutionPlan.workflow_version_id == workflow_version_id,
            ExecutionPlan.profile_id == profile_id,
        )
        return (self.session.scalar(stmt) or 0) + 1

    def create_plan(
        self,
        *,
        workflow_version_id: str,
        profile_id: str,
        environment_fingerprint: str,
        steps: list[dict[str, Any]],
        required_permissions: list[dict[str, Any]] | None = None,
        expected_outputs: list[dict[str, Any]] | None = None,
        expires_at: datetime | None = None,
    ) -> ExecutionPlan:
        revision = self.next_revision(workflow_version_id, profile_id)
        req_perms = required_permissions or []
        exp_outs = expected_outputs or []
        plan_hash = compute_execution_plan_hash(
            workflow_version_id=workflow_version_id,
            profile_id=profile_id,
            plan_revision=revision,
            environment_fingerprint=environment_fingerprint,
            required_permissions=req_perms,
            expected_outputs=exp_outs,
            steps=steps,
        )

        plan = ExecutionPlan(
            id=new_uuid(),
            workflow_version_id=workflow_version_id,
            profile_id=profile_id,
            plan_revision=revision,
            environment_fingerprint=environment_fingerprint,
            plan_hash=plan_hash,
            status=ExecutionPlanStatus.DRAFT.value,
            required_permissions=req_perms,
            expected_outputs=exp_outs,
            expires_at=expires_at,
        )
        self.session.add(plan)
        self.session.flush()

        for step_data in steps:
            step = ExecutionPlanStep(
                id=new_uuid(),
                execution_plan_id=plan.id,
                step_key=step_data["step_key"],
                sequence_number=step_data["sequence_number"],
                action=step_data["action"],
                parameters=step_data.get("parameters", {}),
                resource_references=step_data.get("resource_references", []),
                dependency_keys=step_data.get("dependency_keys", []),
                reasoning_summary=step_data.get("reasoning_summary", ""),
                risk_level=str(step_data.get("risk_level", "LOW")),
                approval_required=bool(step_data.get("approval_required", False)),
                expected_postconditions=step_data.get("expected_postconditions", []),
            )
            self.session.add(step)

        self.session.flush()
        return plan

    def get_plan(self, plan_id: str) -> ExecutionPlan | None:
        stmt = (
            select(ExecutionPlan)
            .options(selectinload(ExecutionPlan.steps))
            .where(ExecutionPlan.id == plan_id)
        )
        return self.session.scalar(stmt)

    def require_plan(self, plan_id: str) -> ExecutionPlan:
        plan = self.get_plan(plan_id)
        if plan is None:
            raise EntityNotFoundError(f"ExecutionPlan '{plan_id}' not found.")
        return plan

    def list_revisions(self, workflow_version_id: str, profile_id: str) -> list[ExecutionPlan]:
        stmt = (
            select(ExecutionPlan)
            .options(selectinload(ExecutionPlan.steps))
            .where(
                ExecutionPlan.workflow_version_id == workflow_version_id,
                ExecutionPlan.profile_id == profile_id,
            )
            .order_by(ExecutionPlan.plan_revision.asc())
        )
        return list(self.session.scalars(stmt))

    def transition_status(self, plan_id: str, target: ExecutionPlanStatus) -> ExecutionPlan:
        plan = self.require_plan(plan_id)
        current = ExecutionPlanStatus(plan.status)
        if current == ExecutionPlanStatus.APPROVED and target in {
            ExecutionPlanStatus.DRAFT,
            ExecutionPlanStatus.PENDING_APPROVAL,
        }:
            raise ImmutableEntityError("Approved ExecutionPlan cannot revert to mutable state.")
        validated = validate_transition("ExecutionPlan", current, target, EXECUTION_PLAN_TRANSITIONS)
        plan.status = validated.value
        now = utc_now()
        if validated == ExecutionPlanStatus.APPROVED and plan.approved_at is None:
            plan.approved_at = now
        elif validated == ExecutionPlanStatus.SUPERSEDED and plan.superseded_at is None:
            plan.superseded_at = now
        self.session.flush()
        return plan

    def supersede_plan(self, plan_id: str) -> ExecutionPlan:
        return self.transition_status(plan_id, ExecutionPlanStatus.SUPERSEDED)
