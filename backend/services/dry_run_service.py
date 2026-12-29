"""Phase 10 Dry-Run Preview, Explicit Permission Consent, and Plan Approval Service."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import status
from sqlalchemy.orm import Session

from backend.core.exceptions import RingCraftAPIError
from backend.domain.enums import (
    AuditEventType,
    ExecutionPlanStatus,
    PermissionGrantStatus,
    RiskLevel,
)
from backend.domain.hashing import compute_execution_plan_hash, sha256_canonical
from backend.domain.identifiers import ensure_utc, utc_now
from backend.repositories import (
    AuditLogRepository,
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    PermissionGrantRepository,
    WorkflowVersionRepository,
)
from backend.schemas.dry_run import (
    DryRunPreviewResponse,
    DryRunStepPreview,
    PermissionConsentRequest,
    PermissionConsentResponse,
    PlanApprovalRequest,
    PlanApprovalResponse,
)
from backend.schemas.permissions import PermissionGrantRead
from backend.security.contracts import PolicyDecisionType, PolicyReasonCode, ProposedAction
from backend.security.operation_policy import OperationPolicy
from backend.security.path_policy import PathPolicyGuard
from backend.security.permission_evaluator import PermissionEvaluator
from backend.security.security_context import TrustedResourceBinding

_ROLLBACK_SUPPORTED_ACTIONS = {
    "create_single_folder",
    "create_multiple_folders",
    "create_file",
    "rename_file",
    "move_file",
    "copy_file",
    "zip_folder",
    "delete_file",
}


class DryRunService:
    """Validates execution plans without mutating files and manages explicit user consent."""

    def __init__(self, session: Session, path_guard: PathPolicyGuard | None = None) -> None:
        self.session = session
        self.path_guard = path_guard or PathPolicyGuard()
        self.operation_policy = OperationPolicy(self.path_guard)
        self.permission_evaluator = PermissionEvaluator()
        self.plans = ExecutionPlanRepository(session)
        self.versions = WorkflowVersionRepository(session)
        self.bindings = EnvironmentBindingRepository(session)
        self.grants = PermissionGrantRepository(session)
        self.audit = AuditLogRepository(session)

    def _recompute_plan_hash(self, plan) -> str:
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
        return compute_execution_plan_hash(
            workflow_version_id=plan.workflow_version_id,
            profile_id=plan.profile_id,
            plan_revision=plan.plan_revision,
            environment_fingerprint=plan.environment_fingerprint,
            required_permissions=plan.required_permissions,
            expected_outputs=plan.expected_outputs,
            steps=step_dicts,
        )

    def _load_trusted_bindings(self, profile_id: str) -> tuple[dict[str, TrustedResourceBinding], str]:
        rows = self.bindings.list_by_profile(profile_id)
        binding_map = {
            b.binding_key: TrustedResourceBinding(
                binding_key=b.binding_key,
                local_root_path=b.local_reference,
                resource_type=b.resource_type,
            )
            for b in rows
        }
        env_fp = sha256_canonical({k: v.local_root_path for k, v in sorted(binding_map.items())})
        return binding_map, env_fp

    def preview_plan(self, *, profile_id: str, execution_plan_id: str) -> DryRunPreviewResponse:
        plan = self.plans.get_plan(execution_plan_id)
        if plan is None or plan.profile_id != profile_id:
            raise RingCraftAPIError("NOT_FOUND", "Execution plan not found.", status.HTTP_404_NOT_FOUND)

        recomputed_hash = self._recompute_plan_hash(plan)
        if recomputed_hash != plan.plan_hash:
            raise RingCraftAPIError(
                PolicyReasonCode.PLAN_HASH_MISMATCH.value,
                "Execution plan failed integrity hash verification.",
                status.HTTP_409_CONFLICT,
            )

        ver = self.versions.require_version(plan.workflow_version_id)
        binding_map, current_env_fp = self._load_trusted_bindings(profile_id)
        environment_changed = current_env_fp != plan.environment_fingerprint
        active_grants = self.grants.list_by_profile_and_version(profile_id, ver.id)

        exp = ensure_utc(plan.expires_at)
        is_expired = plan.status == ExecutionPlanStatus.EXPIRED.value or (exp is not None and utc_now() > exp)
        is_superseded_or_rejected = plan.status in {
            ExecutionPlanStatus.SUPERSEDED.value,
            ExecutionPlanStatus.REJECTED.value,
        }

        step_previews: list[DryRunStepPreview] = []
        missing_perms: list[dict[str, Any]] = []
        blocked_actions: list[str] = []
        approval_steps: list[str] = []
        all_ready = not environment_changed and not is_expired and not is_superseded_or_rejected

        for step in plan.steps:
            spec = self.operation_policy.get_spec(step.action)
            if spec is None:
                all_ready = False
                blocked_actions.append(step.step_key)
                step_previews.append(
                    DryRunStepPreview(
                        step_key=step.step_key,
                        sequence_number=step.sequence_number,
                        action=step.action,
                        dependency_keys=list(step.dependency_keys),
                        affected_paths=[],
                        planned_destinations=[],
                        required_permissions=[],
                        risk_level=RiskLevel.CRITICAL,
                        approval_required=True,
                        policy_status="BLOCKED",
                        reason_code=PolicyReasonCode.UNSUPPORTED_ACTION.value,
                        message=f"Unsupported action '{step.action}'.",
                        rollback_supported=False,
                    )
                )
                continue

            affected = [
                Path(str(step.parameters[k])).name
                for k in ("path", "src_path", "folder_path")
                if k in step.parameters and isinstance(step.parameters[k], str)
            ]
            dests = [
                Path(str(step.parameters[k])).name
                for k in ("dest_path", "output_zip_path")
                if k in step.parameters and isinstance(step.parameters[k], str) and step.parameters[k]
            ]
            req_perm_labels = [f"{op.value}:{ref}" for op in spec.required_operations for ref in step.resource_references]
            if spec.requires_action_approval:
                approval_steps.append(step.step_key)

            op_dec, op_code, op_msg, _ = self.operation_policy.validate_paths_and_operation(
                ProposedAction(
                    action_identifier=step.action,
                    step_key=step.step_key,
                    parameters=step.parameters,
                    resource_references=step.resource_references,
                ),
                binding_map,
            )
            if op_dec != PolicyDecisionType.ALLOW:
                all_ready = False
                blocked_actions.append(step.step_key)
                step_previews.append(
                    DryRunStepPreview(
                        step_key=step.step_key,
                        sequence_number=step.sequence_number,
                        action=step.action,
                        dependency_keys=list(step.dependency_keys),
                        affected_paths=affected,
                        planned_destinations=dests,
                        required_permissions=req_perm_labels,
                        risk_level=spec.risk_level,
                        approval_required=spec.requires_action_approval,
                        policy_status="BLOCKED",
                        reason_code=op_code.value,
                        message=op_msg,
                        rollback_supported=step.action in _ROLLBACK_SUPPORTED_ACTIONS,
                    )
                )
                continue

            man_dec, man_code, man_msg = self.permission_evaluator.evaluate_manifest_coverage(
                manifest_dict=ver.permission_manifest,
                required_operations=spec.required_operations,
                resource_references=step.resource_references,
            )
            if man_dec != PolicyDecisionType.ALLOW:
                all_ready = False
                blocked_actions.append(step.step_key)
                step_previews.append(
                    DryRunStepPreview(
                        step_key=step.step_key,
                        sequence_number=step.sequence_number,
                        action=step.action,
                        dependency_keys=list(step.dependency_keys),
                        affected_paths=affected,
                        planned_destinations=dests,
                        required_permissions=req_perm_labels,
                        risk_level=spec.risk_level,
                        approval_required=spec.requires_action_approval,
                        policy_status="BLOCKED",
                        reason_code=man_code.value,
                        message=man_msg,
                        rollback_supported=step.action in _ROLLBACK_SUPPORTED_ACTIONS,
                    )
                )
                continue

            gr_dec, gr_code, gr_msg = self.permission_evaluator.evaluate_grants(
                grants=active_grants,
                profile_id=profile_id,
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                required_operations=spec.required_operations,
                resource_references=step.resource_references,
            )
            if gr_dec != PolicyDecisionType.ALLOW:
                all_ready = False
                for op in spec.required_operations:
                    for ref in step.resource_references:
                        entry = {"resource_reference": ref, "operation": op.value, "scope": f"{ref}/**"}
                        if entry not in missing_perms:
                            missing_perms.append(entry)
                step_previews.append(
                    DryRunStepPreview(
                        step_key=step.step_key,
                        sequence_number=step.sequence_number,
                        action=step.action,
                        dependency_keys=list(step.dependency_keys),
                        affected_paths=affected,
                        planned_destinations=dests,
                        required_permissions=req_perm_labels,
                        risk_level=spec.risk_level,
                        approval_required=spec.requires_action_approval,
                        policy_status="MISSING_CONSENT",
                        reason_code=gr_code.value,
                        message=gr_msg,
                        rollback_supported=step.action in _ROLLBACK_SUPPORTED_ACTIONS,
                    )
                )
                continue

            step_previews.append(
                DryRunStepPreview(
                    step_key=step.step_key,
                    sequence_number=step.sequence_number,
                    action=step.action,
                    dependency_keys=list(step.dependency_keys),
                    affected_paths=affected,
                    planned_destinations=dests,
                    required_permissions=req_perm_labels,
                    risk_level=spec.risk_level,
                    approval_required=spec.requires_action_approval,
                    policy_status="READY",
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    message="Step validated with active permissions.",
                    rollback_supported=step.action in _ROLLBACK_SUPPORTED_ACTIONS,
                )
            )

        return DryRunPreviewResponse(
            execution_plan_id=plan.id,
            workflow_version_id=ver.id,
            plan_revision=plan.plan_revision,
            plan_hash=plan.plan_hash,
            plan_status=ExecutionPlanStatus(plan.status),
            environment_fingerprint=plan.environment_fingerprint,
            environment_changed=environment_changed,
            can_approve=all_ready and len(blocked_actions) == 0 and len(missing_perms) == 0,
            steps=step_previews,
            expected_outputs=list(plan.expected_outputs),
            required_permissions=list(plan.required_permissions),
            missing_permissions=missing_perms,
            blocked_actions=blocked_actions,
            approval_required_steps=approval_steps,
            rollback_available=any(s.rollback_supported for s in step_previews),
        )

    def record_permission_consent(
        self,
        payload: PermissionConsentRequest,
        *,
        request_id: str | None = None,
    ) -> PermissionConsentResponse:
        plan = self.plans.get_plan(payload.execution_plan_id)
        if plan is None or plan.profile_id != payload.profile_id:
            raise RingCraftAPIError("NOT_FOUND", "Execution plan not found.", status.HTTP_404_NOT_FOUND)

        if self._recompute_plan_hash(plan) != plan.plan_hash or plan.plan_hash != payload.expected_plan_hash:
            raise RingCraftAPIError(
                PolicyReasonCode.PLAN_HASH_MISMATCH.value,
                "Plan hash mismatch; run a fresh dry-run preview.",
                status.HTTP_409_CONFLICT,
            )

        if plan.status in {
            ExecutionPlanStatus.SUPERSEDED.value,
            ExecutionPlanStatus.EXPIRED.value,
            ExecutionPlanStatus.REJECTED.value,
        }:
            raise RingCraftAPIError(
                PolicyReasonCode.PLAN_SUPERSEDED.value,
                f"Cannot grant consent for plan in status '{plan.status}'.",
                status.HTTP_409_CONFLICT,
            )

        ver = self.versions.require_version(plan.workflow_version_id)
        created_grants: list[PermissionGrantRead] = []
        granted_count = 0
        denied_count = 0

        for item in payload.decisions:
            man_dec, _, man_msg = self.permission_evaluator.evaluate_manifest_coverage(
                manifest_dict=ver.permission_manifest,
                required_operations=(item.operation,),
                resource_references=[item.resource_reference],
            )
            if man_dec != PolicyDecisionType.ALLOW:
                raise RingCraftAPIError(
                    PolicyReasonCode.MANIFEST_SCOPE_MISMATCH.value,
                    f"Requested consent exceeds manifest: {man_msg}",
                    status.HTTP_403_FORBIDDEN,
                )

            grant_status = (
                PermissionGrantStatus.GRANTED
                if item.decision == "GRANTED"
                else PermissionGrantStatus.DENIED
            )
            row = self.grants.create_grant_record(
                profile_id=payload.profile_id,
                workflow_version_id=ver.id,
                execution_plan_id=plan.id,
                resource_reference=item.resource_reference,
                operation=item.operation,
                scope=item.scope,
                status=grant_status,
                expires_at=item.expires_at,
            )
            if grant_status == PermissionGrantStatus.GRANTED:
                granted_count += 1
                evt = AuditEventType.PERMISSION_GRANTED
            else:
                denied_count += 1
                evt = AuditEventType.PERMISSION_DENIED

            self.audit.append(
                event_type=evt,
                profile_id=payload.profile_id,
                message=f"User {item.decision.lower()} {item.operation.value} on '{item.resource_reference}'.",
                structured_metadata={"execution_plan_id": plan.id, "plan_hash": plan.plan_hash},
                request_id=request_id,
            )
            created_grants.append(PermissionGrantRead.model_validate(row))

        return PermissionConsentResponse(
            execution_plan_id=plan.id,
            plan_hash=plan.plan_hash,
            granted_count=granted_count,
            denied_count=denied_count,
            grants=created_grants,
        )

    def approve_plan(
        self,
        payload: PlanApprovalRequest,
        *,
        request_id: str | None = None,
    ) -> PlanApprovalResponse:
        preview = self.preview_plan(
            profile_id=payload.profile_id,
            execution_plan_id=payload.execution_plan_id,
        )
        if preview.plan_hash != payload.expected_plan_hash:
            raise RingCraftAPIError(
                PolicyReasonCode.PLAN_HASH_MISMATCH.value,
                "Plan hash mismatch; approval requires exact previewed plan.",
                status.HTTP_409_CONFLICT,
            )
        if preview.environment_changed:
            raise RingCraftAPIError(
                PolicyReasonCode.PLAN_NOT_APPROVED.value,
                "Environment bindings changed since plan creation; replan and preview again.",
                status.HTTP_409_CONFLICT,
            )
        if not preview.can_approve:
            raise RingCraftAPIError(
                PolicyReasonCode.PERMISSION_MISSING.value,
                "Plan cannot be approved due to missing permissions, blocked actions, or invalid status.",
                status.HTTP_409_CONFLICT,
            )

        approved = self.plans.transition_status(payload.execution_plan_id, ExecutionPlanStatus.APPROVED)
        self.audit.append(
            event_type=AuditEventType.VERIFICATION_COMPLETED,
            profile_id=payload.profile_id,
            message=f"Approved execution plan revision {approved.plan_revision}.",
            structured_metadata={"execution_plan_id": approved.id, "plan_hash": approved.plan_hash},
            request_id=request_id,
        )
        return PlanApprovalResponse(
            execution_plan_id=approved.id,
            plan_hash=approved.plan_hash,
            status=ExecutionPlanStatus(approved.status),
            approved_at=approved.approved_at,
        )
