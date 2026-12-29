"""Deterministic HITL approval requirement and binding evaluator."""

from __future__ import annotations

from backend.domain.enums import HITLApprovalStatus
from backend.domain.identifiers import ensure_utc, utc_now
from backend.models.hitl_approval import HITLApproval
from backend.security.contracts import PolicyDecisionType, PolicyReasonCode


class ApprovalEvaluator:
    """Evaluates whether an action requires HITL approval and validates persisted approvals."""

    def evaluate_approval(
        self,
        *,
        requires_approval: bool,
        approvals: list[HITLApproval],
        profile_id: str,
        workflow_run_id: str | None,
        action_fingerprint: str | None,
        plan_hash: str | None,
    ) -> tuple[PolicyDecisionType, PolicyReasonCode, str]:
        if not requires_approval:
            return PolicyDecisionType.ALLOW, PolicyReasonCode.POLICY_ALLOWED, "No action-specific approval required."

        if not approvals:
            return (
                PolicyDecisionType.REQUIRE_APPROVAL,
                PolicyReasonCode.APPROVAL_REQUIRED,
                "Action requires explicit human approval.",
            )

        now = utc_now()
        for apr in approvals:
            if apr.profile_id != profile_id:
                continue
            if workflow_run_id is not None and apr.workflow_run_id != workflow_run_id:
                continue
            if action_fingerprint is not None and apr.action_fingerprint != action_fingerprint:
                continue
            if plan_hash is not None and apr.plan_hash != plan_hash:
                continue

            if apr.status == HITLApprovalStatus.REJECTED.value:
                return PolicyDecisionType.DENY, PolicyReasonCode.APPROVAL_REJECTED, "Action approval was rejected."
            if apr.status == HITLApprovalStatus.EXPIRED.value:
                return PolicyDecisionType.DENY, PolicyReasonCode.APPROVAL_EXPIRED, "Action approval has expired."
            if apr.status == HITLApprovalStatus.APPROVED.value:
                exp = ensure_utc(apr.expires_at)
                if exp is not None and now > exp:
                    return PolicyDecisionType.DENY, PolicyReasonCode.APPROVAL_EXPIRED, "Action approval has expired."
                return PolicyDecisionType.ALLOW, PolicyReasonCode.POLICY_ALLOWED, "Valid HITL approval verified."

        return (
            PolicyDecisionType.REQUIRE_APPROVAL,
            PolicyReasonCode.APPROVAL_REQUIRED,
            "No matching approved HITL record found for this action and plan.",
        )
