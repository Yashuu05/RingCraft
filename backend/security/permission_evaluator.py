"""Deterministic PermissionManifest and PermissionGrant evaluator (deny-by-default)."""

from __future__ import annotations

from typing import Any

from backend.domain.enums import PermissionGrantStatus, PermissionOperation
from backend.domain.hashing import compute_grant_fingerprint
from backend.domain.identifiers import ensure_utc, utc_now
from backend.models.permission_grant import PermissionGrant
from backend.security.contracts import PolicyDecisionType, PolicyReasonCode


class PermissionEvaluator:
    """Verifies manifest declaration coverage and active local PermissionGrant records."""

    def evaluate_manifest_coverage(
        self,
        *,
        manifest_dict: dict[str, Any],
        required_operations: tuple[PermissionOperation, ...],
        resource_references: list[str],
    ) -> tuple[PolicyDecisionType, PolicyReasonCode, str]:
        requests = manifest_dict.get("requests", [])
        if not isinstance(requests, list) or not requests:
            return (
                PolicyDecisionType.DENY,
                PolicyReasonCode.MANIFEST_SCOPE_MISMATCH,
                "Workflow permission manifest declares no capabilities.",
            )

        for op in required_operations:
            for ref in resource_references:
                matched = any(
                    r.get("operation") == op.value and r.get("resource_reference") == ref
                    for r in requests
                    if isinstance(r, dict)
                )
                if not matched:
                    return (
                        PolicyDecisionType.DENY,
                        PolicyReasonCode.MANIFEST_SCOPE_MISMATCH,
                        f"Manifest does not declare '{op.value}' on '{ref}'.",
                    )

        return PolicyDecisionType.ALLOW, PolicyReasonCode.POLICY_ALLOWED, "Manifest covers requested operations."

    def evaluate_grants(
        self,
        *,
        grants: list[PermissionGrant],
        profile_id: str,
        workflow_version_id: str,
        execution_plan_id: str | None,
        required_operations: tuple[PermissionOperation, ...],
        resource_references: list[str],
    ) -> tuple[PolicyDecisionType, PolicyReasonCode, str]:
        if not resource_references:
            return (
                PolicyDecisionType.DENY,
                PolicyReasonCode.PERMISSION_SCOPE_MISMATCH,
                "No resource reference provided for permission evaluation.",
            )

        now = utc_now()
        for op in required_operations:
            for ref in resource_references:
                candidates = [
                    g for g in grants
                    if g.resource_reference == ref and g.operation == op.value
                ]
                if not candidates:
                    return (
                        PolicyDecisionType.DENY,
                        PolicyReasonCode.PERMISSION_MISSING,
                        f"Missing permission grant for '{op.value}' on '{ref}'.",
                    )

                active_found = False
                last_reason = PolicyReasonCode.PERMISSION_MISSING
                last_msg = f"No active permission grant for '{op.value}' on '{ref}'."

                for grant in candidates:
                    if grant.profile_id != profile_id:
                        last_reason = PolicyReasonCode.CROSS_PROFILE_ACCESS
                        last_msg = "Permission grant belongs to a different profile."
                        continue
                    if grant.workflow_version_id != workflow_version_id:
                        last_reason = PolicyReasonCode.PERMISSION_SCOPE_MISMATCH
                        last_msg = "Permission grant belongs to a different workflow version."
                        continue
                    if grant.execution_plan_id is not None and grant.execution_plan_id != execution_plan_id:
                        last_reason = PolicyReasonCode.PERMISSION_SCOPE_MISMATCH
                        last_msg = "Permission grant is bound to a different execution plan."
                        continue

                    expected_fp = compute_grant_fingerprint(
                        profile_id=grant.profile_id,
                        workflow_version_id=grant.workflow_version_id,
                        execution_plan_id=grant.execution_plan_id,
                        resource_reference=grant.resource_reference,
                        operation=grant.operation,
                        scope=grant.scope,
                    )
                    if grant.grant_fingerprint != expected_fp:
                        last_reason = PolicyReasonCode.PERMISSION_SCOPE_MISMATCH
                        last_msg = "Permission grant fingerprint integrity check failed."
                        continue

                    if grant.status == PermissionGrantStatus.REVOKED.value:
                        last_reason = PolicyReasonCode.PERMISSION_REVOKED
                        last_msg = "Permission grant has been revoked."
                        continue
                    if grant.status == PermissionGrantStatus.EXPIRED.value:
                        last_reason = PolicyReasonCode.PERMISSION_EXPIRED
                        last_msg = "Permission grant has expired."
                        continue
                    if grant.status != PermissionGrantStatus.GRANTED.value:
                        last_reason = PolicyReasonCode.PERMISSION_MISSING
                        last_msg = f"Permission grant status '{grant.status}' is not active."
                        continue

                    exp = ensure_utc(grant.expires_at)
                    if exp is not None and now > exp:
                        last_reason = PolicyReasonCode.PERMISSION_EXPIRED
                        last_msg = "Permission grant has expired."
                        continue

                    active_found = True
                    break

                if not active_found:
                    return PolicyDecisionType.DENY, last_reason, last_msg

        return PolicyDecisionType.ALLOW, PolicyReasonCode.POLICY_ALLOWED, "All required permissions are granted."
