"""Central DeterministicPolicyEngine combining all Phase 04 security validators."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from backend.domain.enums import RiskLevel
from backend.domain.hashing import compute_action_fingerprint
from backend.models.execution_plan import ExecutionPlan
from backend.models.hitl_approval import HITLApproval
from backend.models.permission_grant import PermissionGrant
from backend.models.workflow_version import WorkflowVersion
from backend.repositories import (
    ExecutionPlanRepository,
    HITLApprovalRepository,
    PermissionGrantRepository,
    WorkflowVersionRepository,
)
from backend.security.approval_evaluator import ApprovalEvaluator
from backend.security.contracts import (
    EvaluationMode,
    PolicyDecision,
    PolicyDecisionType,
    PolicyReasonCode,
    ProposedAction,
    SecurityPolicyConfig,
)
from backend.security.operation_policy import OperationPolicy
from backend.security.path_policy import PathPolicyGuard
from backend.security.permission_evaluator import PermissionEvaluator
from backend.security.plan_validator import ExecutionPlanValidator
from backend.security.security_context import SecurityContext


class DeterministicPolicyEngine:
    """
    Fail-closed, deterministic policy engine.
    Never invokes an LLM, never mutates files, and never persists grants.
    """

    def __init__(
        self,
        *,
        session: Session | None = None,
        config: SecurityPolicyConfig | None = None,
    ) -> None:
        self.session = session
        self.config = config or SecurityPolicyConfig()
        self.path_guard = PathPolicyGuard(self.config)
        self.operation_policy = OperationPolicy(self.path_guard)
        self.permission_evaluator = PermissionEvaluator()
        self.plan_validator = ExecutionPlanValidator()
        self.approval_evaluator = ApprovalEvaluator()

    def _deny(
        self,
        context: SecurityContext,
        proposed: ProposedAction,
        reason_code: PolicyReasonCode,
        message: str,
        *,
        risk_level: RiskLevel = RiskLevel.HIGH,
        action_fingerprint: str | None = None,
    ) -> PolicyDecision:
        return PolicyDecision(
            decision=PolicyDecisionType.DENY,
            reason_code=reason_code,
            message=message,
            risk_level=risk_level,
            action_identifier=proposed.action_identifier,
            profile_id=context.authenticated_local_profile_id,
            workflow_version_id=context.workflow_version_id,
            execution_plan_id=context.execution_plan_id,
            plan_hash=context.plan_hash,
            step_key=proposed.step_key,
            action_fingerprint=action_fingerprint,
            policy_version=self.config.policy_version,
        )

    def evaluate_action(
        self,
        context: SecurityContext,
        proposed: ProposedAction,
        evaluation_mode: EvaluationMode = EvaluationMode.EXECUTION_AUTHORIZATION,
        *,
        workflow_version: WorkflowVersion | None = None,
        execution_plan: ExecutionPlan | None = None,
        grants: list[PermissionGrant] | None = None,
        approvals: list[HITLApproval] | None = None,
    ) -> PolicyDecision:
        """Evaluate a proposed action deterministically following the 16-step precedence order."""
        try:
            # 1-2. Application mode & trusted context
            if context.application_mode == "CLOUD" or context.firebase_uid_only:
                return self._deny(
                    context,
                    proposed,
                    PolicyReasonCode.CLOUD_EXECUTION_BLOCKED,
                    "CLOUD mode or Firebase identity alone cannot authorise local filesystem actions.",
                    risk_level=RiskLevel.CRITICAL,
                )

            if not context.authenticated_local_profile_id or not context.workflow_version_id:
                return self._deny(
                    context,
                    proposed,
                    PolicyReasonCode.INVALID_SECURITY_CONTEXT,
                    "Missing authenticated local profile or workflow version in security context.",
                )

            # 3-4. Supported action & spec
            spec = self.operation_policy.get_spec(proposed.action_identifier)
            if spec is None:
                return self._deny(
                    context,
                    proposed,
                    PolicyReasonCode.UNSUPPORTED_ACTION,
                    f"Action '{proposed.action_identifier}' is not supported.",
                    risk_level=RiskLevel.CRITICAL,
                )

            # Load authoritative DB records when session is provided and objects weren't pre-loaded
            wf_ver = workflow_version
            if wf_ver is None and self.session is not None:
                wf_ver = WorkflowVersionRepository(self.session).get_version(context.workflow_version_id)

            plan = execution_plan
            if plan is None and self.session is not None and context.execution_plan_id:
                plan = ExecutionPlanRepository(self.session).get_plan(context.execution_plan_id)

            # 5-6. Execution plan integrity & action fingerprint (for EXECUTION_AUTHORIZATION)
            action_fp = compute_action_fingerprint(
                action=proposed.action_identifier,
                parameters=proposed.parameters,
                resource_references=proposed.resource_references,
            )
            if evaluation_mode == EvaluationMode.EXECUTION_AUTHORIZATION:
                p_dec, p_code, p_msg, verified_fp = self.plan_validator.validate_for_execution(
                    plan=plan,
                    profile_id=context.authenticated_local_profile_id,
                    workflow_version_id=context.workflow_version_id,
                    expected_plan_hash=context.plan_hash,
                    proposed=proposed,
                )
                if p_dec != PolicyDecisionType.ALLOW:
                    return self._deny(
                        context,
                        proposed,
                        p_code,
                        p_msg,
                        risk_level=spec.risk_level,
                        action_fingerprint=verified_fp or action_fp,
                    )
                action_fp = verified_fp or action_fp

            # 7-12. Resource bindings, filesystem scope, sensitive resources, recursion & operation rules
            op_dec, op_code, op_msg, matched_keys = self.operation_policy.validate_paths_and_operation(
                proposed,
                context.allowed_resource_bindings,
            )
            if op_dec != PolicyDecisionType.ALLOW:
                return self._deny(
                    context,
                    proposed,
                    op_code,
                    op_msg,
                    risk_level=spec.risk_level,
                    action_fingerprint=action_fp,
                )

            effective_refs = proposed.resource_references or matched_keys

            # 13. Permission manifest coverage
            manifest_dict: dict[str, Any] = wf_ver.permission_manifest if wf_ver is not None else {}
            man_dec, man_code, man_msg = self.permission_evaluator.evaluate_manifest_coverage(
                manifest_dict=manifest_dict,
                required_operations=spec.required_operations,
                resource_references=effective_refs,
            )
            if man_dec != PolicyDecisionType.ALLOW:
                return self._deny(
                    context,
                    proposed,
                    man_code,
                    man_msg,
                    risk_level=spec.risk_level,
                    action_fingerprint=action_fp,
                )

            # 14. Permission grants
            if grants is None and self.session is not None:
                grants = PermissionGrantRepository(self.session).list_by_profile_and_version(
                    context.authenticated_local_profile_id,
                    context.workflow_version_id,
                )
            grant_dec, grant_code, grant_msg = self.permission_evaluator.evaluate_grants(
                grants=grants or [],
                profile_id=context.authenticated_local_profile_id,
                workflow_version_id=context.workflow_version_id,
                execution_plan_id=context.execution_plan_id,
                required_operations=spec.required_operations,
                resource_references=effective_refs,
            )
            if grant_dec != PolicyDecisionType.ALLOW:
                return self._deny(
                    context,
                    proposed,
                    grant_code,
                    grant_msg,
                    risk_level=spec.risk_level,
                    action_fingerprint=action_fp,
                )

            # 15. Approval requirements
            if approvals is None and self.session is not None and context.workflow_run_id:
                approvals = HITLApprovalRepository(self.session).list_pending(context.workflow_run_id)
            apr_dec, apr_code, apr_msg = self.approval_evaluator.evaluate_approval(
                requires_approval=spec.requires_action_approval,
                approvals=approvals or [],
                profile_id=context.authenticated_local_profile_id,
                workflow_run_id=context.workflow_run_id,
                action_fingerprint=action_fp,
                plan_hash=context.plan_hash,
            )

            return PolicyDecision(
                decision=apr_dec,
                reason_code=apr_code,
                message=apr_msg,
                risk_level=spec.risk_level,
                action_identifier=proposed.action_identifier,
                profile_id=context.authenticated_local_profile_id,
                workflow_version_id=context.workflow_version_id,
                execution_plan_id=context.execution_plan_id,
                plan_hash=context.plan_hash,
                step_key=proposed.step_key,
                action_fingerprint=action_fp,
                required_permissions=[op.value for op in spec.required_operations],
                approval_required=spec.requires_action_approval,
                policy_version=self.config.policy_version,
            )
        except Exception:
            return self._deny(
                context,
                proposed,
                PolicyReasonCode.POLICY_EVALUATION_FAILED,
                "Policy evaluation failed closed due to an internal validation error.",
                risk_level=RiskLevel.CRITICAL,
            )
