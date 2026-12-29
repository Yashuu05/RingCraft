"""ExecutionPlan integrity, hash recomputation, and step/fingerprint validation."""

from __future__ import annotations

from backend.domain.enums import ExecutionPlanStatus
from backend.domain.hashing import compute_action_fingerprint, compute_execution_plan_hash
from backend.domain.identifiers import ensure_utc, utc_now
from backend.models.execution_plan import ExecutionPlan
from backend.security.contracts import PolicyDecisionType, PolicyReasonCode, ProposedAction


class ExecutionPlanValidator:
    """Verifies immutable ExecutionPlan integrity and exact step/action matching."""

    def validate_for_execution(
        self,
        *,
        plan: ExecutionPlan | None,
        profile_id: str,
        workflow_version_id: str,
        expected_plan_hash: str | None,
        proposed: ProposedAction,
    ) -> tuple[PolicyDecisionType, PolicyReasonCode, str, str | None]:
        """Returns (decision, reason_code, message, computed_action_fingerprint)."""
        if plan is None:
            return PolicyDecisionType.DENY, PolicyReasonCode.PLAN_NOT_APPROVED, "Execution plan not found.", None

        if plan.profile_id != profile_id:
            return PolicyDecisionType.DENY, PolicyReasonCode.CROSS_PROFILE_ACCESS, "Plan belongs to another profile.", None

        if plan.workflow_version_id != workflow_version_id:
            return PolicyDecisionType.DENY, PolicyReasonCode.PLAN_HASH_MISMATCH, "Plan workflow_version_id mismatch.", None

        if plan.status == ExecutionPlanStatus.SUPERSEDED.value:
            return PolicyDecisionType.DENY, PolicyReasonCode.PLAN_SUPERSEDED, "Execution plan has been superseded.", None
        if plan.status == ExecutionPlanStatus.EXPIRED.value:
            return PolicyDecisionType.DENY, PolicyReasonCode.PLAN_EXPIRED, "Execution plan has expired.", None
        if plan.status != ExecutionPlanStatus.APPROVED.value:
            return PolicyDecisionType.DENY, PolicyReasonCode.PLAN_NOT_APPROVED, "Execution plan is not approved.", None

        exp = ensure_utc(plan.expires_at)
        if exp is not None and utc_now() > exp:
            return PolicyDecisionType.DENY, PolicyReasonCode.PLAN_EXPIRED, "Execution plan has expired.", None

        # Recompute canonical plan_hash from persisted steps (never trust stored hash alone)
        step_dicts = [
            {
                "step_key": s.step_key,
                "sequence_number": s.sequence_number,
                "action": s.action,
                "parameters": s.parameters,
                "resource_references": s.resource_references,
                "dependency_keys": s.dependency_keys,
                "risk_level": s.risk_level,
                "approval_required": s.approval_required,
                "expected_postconditions": s.expected_postconditions,
            }
            for s in plan.steps
        ]
        recomputed_hash = compute_execution_plan_hash(
            workflow_version_id=plan.workflow_version_id,
            profile_id=plan.profile_id,
            plan_revision=plan.plan_revision,
            environment_fingerprint=plan.environment_fingerprint,
            required_permissions=plan.required_permissions,
            expected_outputs=plan.expected_outputs,
            steps=step_dicts,
        )
        if recomputed_hash != plan.plan_hash or (expected_plan_hash and expected_plan_hash != recomputed_hash):
            return PolicyDecisionType.DENY, PolicyReasonCode.PLAN_HASH_MISMATCH, "Execution plan hash mismatch.", None

        matching_step = next((s for s in plan.steps if s.step_key == proposed.step_key), None)
        if matching_step is None:
            return PolicyDecisionType.DENY, PolicyReasonCode.PLAN_HASH_MISMATCH, "Proposed step is not in approved plan.", None

        if matching_step.action != proposed.action_identifier or matching_step.parameters != proposed.parameters:
            return PolicyDecisionType.DENY, PolicyReasonCode.ACTION_FINGERPRINT_MISMATCH, "Proposed action/parameters do not match approved plan step.", None

        computed_fp = compute_action_fingerprint(
            action=proposed.action_identifier,
            parameters=proposed.parameters,
            resource_references=proposed.resource_references or matching_step.resource_references,
        )
        if proposed.expected_action_fingerprint and proposed.expected_action_fingerprint != computed_fp:
            return PolicyDecisionType.DENY, PolicyReasonCode.ACTION_FINGERPRINT_MISMATCH, "Action fingerprint mismatch.", computed_fp

        return PolicyDecisionType.ALLOW, PolicyReasonCode.POLICY_ALLOWED, "Execution plan integrity verified.", computed_fp
