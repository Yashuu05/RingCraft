"""Phase 09 Adaptive Intelligence, Personalisation & Safe Replanning Service."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.domain.enums import ExecutionPlanStatus
from backend.domain.hashing import sha256_canonical
from backend.models.execution_plan import ExecutionPlan
from backend.models.user_profile import UserProfile
from backend.models.workflow_version import WorkflowVersion
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    UserProfileRepository,
    WorkflowVersionRepository,
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.schemas.profile import UserPreferences
from backend.security.contracts import PolicyDecisionType, ProposedAction
from backend.security.operation_policy import OperationPolicy
from backend.security.path_policy import PathPolicyGuard
from backend.security.permission_evaluator import PermissionEvaluator
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.domain_service import WorkflowDomainService
from backend.workflow.guarded_tools import TOOL_INPUT_SCHEMAS
from backend.workflow.planner_service import _resolve_symbolic_value
from backend.workflow.response_schema import (
    ArtifactCandidate,
    DynamicPlanProposal,
    InputResolution,
    ScannerResult,
)


def apply_naming_convention(filename: str, convention: str) -> str:
    """Format a filename stem according to user preference without altering extension."""
    p = Path(filename)
    stem = p.stem
    suffix = p.suffix
    tokens = [t for t in re.split(r"[^a-zA-Z0-9]+", stem) if t]
    if not tokens:
        return filename
    if convention == "kebab-case":
        return "-".join(t.lower() for t in tokens) + suffix
    if convention == "title_case":
        return "_".join(t.capitalize() for t in tokens) + suffix
    # Default snake_case
    return "_".join(t.lower() for t in tokens) + suffix


class AdaptiveOutcome(BaseModel):
    status: Literal[
        "planned",
        "clarification_required",
        "rejected",
        "replan_limit_exceeded",
        "failed",
    ]
    workflow_version_id: str | None = None
    execution_plan_id: str | None = None
    plan_revision: int | None = None
    plan_hash: str | None = None
    superseded_plan_id: str | None = None
    preferred_language: str = "en"
    resolved_paths_summary: dict[str, str] = Field(default_factory=dict)
    clarification_requirements: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class AdaptiveWorkflowService:
    """
    Reuses portable WorkflowVersions across user profiles and changing environments,
    applying user preferences, structured clarifications, and bounded replanning.
    """

    def __init__(
        self,
        *,
        session: Session,
        path_guard: PathPolicyGuard | None = None,
        max_replan_attempts: int = 2,
    ) -> None:
        self.session = session
        self.path_guard = path_guard or PathPolicyGuard()
        self.operation_policy = OperationPolicy(self.path_guard)
        self.permission_evaluator = PermissionEvaluator()
        self.domain_service = WorkflowDomainService(session)
        self.max_replan_attempts = min(max(max_replan_attempts, 1), 3)

    def build_profile_context(
        self,
        *,
        profile_id: str,
        workflow_version_id: str,
    ) -> tuple[UserProfile, UserPreferences, SecurityContext]:
        profile = UserProfileRepository(self.session).require_by_id(profile_id)
        prefs = UserPreferences(**(profile.preferences_json or {}))
        bindings_list = EnvironmentBindingRepository(self.session).list_by_profile(profile_id)
        bindings = {
            b.binding_key: TrustedResourceBinding(
                binding_key=b.binding_key,
                local_root_path=b.local_reference,
                resource_type=b.resource_type,
            )
            for b in bindings_list
        }
        ctx = SecurityContext(
            application_mode="LOCAL",
            authenticated_local_profile_id=profile.id,
            workflow_version_id=workflow_version_id,
            allowed_resource_bindings=bindings,
        )
        return profile, prefs, ctx

    def resolve_clarifications(
        self,
        scanner_result: ScannerResult,
        clarifications: dict[str, str],
    ) -> tuple[ScannerResult, list[str]]:
        """
        Apply user-selected candidate paths to AMBIGUOUS/MISSING scanner inputs.
        Rejects any selection not grounded in discovered inventory/candidates.
        """
        if not clarifications:
            return scanner_result, []

        valid_inventory_paths = {
            f"{e.binding_key}/{e.relative_path}"
            for e in scanner_result.inventory.entries
            if e.item_type == "file"
        }
        updated = scanner_result.model_copy(deep=True)
        errors: list[str] = []

        for res in updated.resolved_inputs:
            if res.input_name in clarifications:
                chosen = clarifications[res.input_name].replace("\\", "/").lstrip("/")
                if chosen not in valid_inventory_paths:
                    errors.append(
                        f"Clarification '{chosen}' for '{res.input_name}' is not in discovered inventory."
                    )
                    continue
                b_key, rel = chosen.split("/", 1)
                cand = ArtifactCandidate(
                    binding_key=b_key,
                    relative_path=rel,
                    name=Path(rel).name,
                    confidence=1.0,
                    match_reason="user_clarified",
                )
                res.status = "FOUND"
                res.selected_candidate = cand
                res.clarification_required = False
                res.evidence = f"User selected '{chosen}'."

        updated.missing_inputs = [r.input_name for r in updated.resolved_inputs if r.status == "MISSING"]
        updated.ambiguous_inputs = [r.input_name for r in updated.resolved_inputs if r.status == "AMBIGUOUS"]
        updated.unresolved_inputs = updated.missing_inputs + updated.ambiguous_inputs
        updated.clarification_requirements = [
            f"Clarification needed for '{r.input_name}' ({r.status})."
            for r in updated.resolved_inputs
            if r.status in {"MISSING", "AMBIGUOUS"}
        ]
        return updated, errors

    def adapt_and_plan_for_profile(
        self,
        *,
        profile_id: str,
        workflow_version_id: str,
        scanner_result: ScannerResult,
        llm_adapter: Callable[[str, UserProfile, UserPreferences, ScannerResult], DynamicPlanProposal],
        clarifications: dict[str, str] | None = None,
        replan_attempt: int = 0,
    ) -> AdaptiveOutcome:
        if replan_attempt > self.max_replan_attempts:
            return AdaptiveOutcome(
                status="replan_limit_exceeded",
                workflow_version_id=workflow_version_id,
                errors=[f"Exceeded maximum replanning attempts ({self.max_replan_attempts})."],
            )

        profile, prefs, ctx = self.build_profile_context(
            profile_id=profile_id,
            workflow_version_id=workflow_version_id,
        )
        ver = WorkflowVersionRepository(self.session).require_version(workflow_version_id)

        resolved_scan, clar_errs = self.resolve_clarifications(scanner_result, clarifications or {})
        if clar_errs:
            return AdaptiveOutcome(
                status="rejected",
                workflow_version_id=ver.id,
                preferred_language=profile.preferred_language,
                errors=clar_errs,
            )

        if resolved_scan.missing_inputs or resolved_scan.ambiguous_inputs:
            return AdaptiveOutcome(
                status="clarification_required",
                workflow_version_id=ver.id,
                preferred_language=profile.preferred_language,
                clarification_requirements=resolved_scan.clarification_requirements,
            )

        prompt_summary = (
            f"Goal={ver.goal_template}; Lang={profile.preferred_language}; "
            f"Naming={prefs.output_naming_convention}; DefaultOut={prefs.default_output_folder_key}"
        )
        try:
            proposal = llm_adapter(prompt_summary, profile, prefs, resolved_scan)
        except Exception as exc:
            return AdaptiveOutcome(
                status="failed",
                workflow_version_id=ver.id,
                preferred_language=profile.preferred_language,
                errors=[f"Adaptive planner failed: {exc}"],
            )

        concrete_steps: list[ExecutionPlanStepSchema] = []
        required_permissions: list[dict[str, Any]] = []
        resolved_summary: dict[str, str] = {}

        for step in proposal.steps:
            spec = self.operation_policy.get_spec(step.action)
            schema_cls = TOOL_INPUT_SCHEMAS.get(step.action)
            if spec is None or schema_cls is None:
                return AdaptiveOutcome(
                    status="rejected",
                    workflow_version_id=ver.id,
                    errors=[f"Unsupported action '{step.action}'."],
                )

            try:
                resolved_params = _resolve_symbolic_value(step.parameters, ctx)
            except ValueError as exc:
                return AdaptiveOutcome(status="rejected", workflow_version_id=ver.id, errors=[str(exc)])

            # Personalise output filename on create_file / zip_folder & adapt existing destination collisions
            for key_name in ("path", "output_zip_path", "dest_path"):
                if key_name in resolved_params and isinstance(resolved_params[key_name], str) and resolved_params[key_name]:
                    p = Path(resolved_params[key_name])
                    styled = p.with_name(apply_naming_convention(p.name, prefs.output_naming_convention))
                    if step.action in {"create_file", "zip_folder", "copy_file"} and styled.exists():
                        # Adapt destination instead of overwriting
                        styled = styled.with_name(f"{styled.stem}_v{replan_attempt + 2}{styled.suffix}")
                    resolved_params[key_name] = str(styled)
                    resolved_summary[step.step_key] = styled.name

            try:
                schema_cls(**resolved_params)
            except Exception as exc:
                return AdaptiveOutcome(
                    status="rejected",
                    workflow_version_id=ver.id,
                    errors=[f"Invalid parameters in '{step.step_key}': {exc}"],
                )

            # Prevent silent permission expansion beyond WorkflowVersion.permission_manifest
            man_dec, _, man_msg = self.permission_evaluator.evaluate_manifest_coverage(
                manifest_dict=ver.permission_manifest,
                required_operations=spec.required_operations,
                resource_references=step.resource_references,
            )
            if man_dec != PolicyDecisionType.ALLOW:
                return AdaptiveOutcome(
                    status="rejected",
                    workflow_version_id=ver.id,
                    errors=[f"Silent permission expansion blocked: {man_msg}"],
                )

            dec, code, msg, _ = self.operation_policy.validate_paths_and_operation(
                ProposedAction(
                    action_identifier=step.action,
                    step_key=step.step_key,
                    parameters=resolved_params,
                    resource_references=step.resource_references,
                ),
                ctx.allowed_resource_bindings,
            )
            if dec != PolicyDecisionType.ALLOW:
                return AdaptiveOutcome(
                    status="rejected",
                    workflow_version_id=ver.id,
                    errors=[f"[{code.value}] {msg}"],
                )

            for op in spec.required_operations:
                for ref in step.resource_references:
                    perm_entry = {
                        "resource_reference": ref,
                        "operation": op.value,
                        "scope": f"{ref}/**",
                        "required": True,
                        "risk_level": spec.risk_level.value,
                        "approval_required": spec.requires_action_approval,
                        "justification": step.reasoning_summary or f"Required for {step.action}",
                    }
                    if perm_entry not in required_permissions:
                        required_permissions.append(perm_entry)

            concrete_steps.append(
                ExecutionPlanStepSchema(
                    step_key=step.step_key,
                    sequence_number=step.sequence_number,
                    action=step.action,
                    parameters=resolved_params,
                    resource_references=list(step.resource_references),
                    dependency_keys=list(step.dependency_keys),
                    reasoning_summary=step.reasoning_summary,
                    risk_level=spec.risk_level,
                    approval_required=spec.requires_action_approval,
                    expected_postconditions=list(step.expected_postconditions),
                )
            )

        # Supersede any prior non-superseded plans for (workflow_version_id, profile_id)
        plan_repo = ExecutionPlanRepository(self.session)
        existing_plans = plan_repo.list_revisions(ver.id, profile.id)
        superseded_id: str | None = None
        for prev in existing_plans:
            if prev.status in {
                ExecutionPlanStatus.DRAFT.value,
                ExecutionPlanStatus.PENDING_APPROVAL.value,
                ExecutionPlanStatus.APPROVED.value,
            }:
                plan_repo.supersede_plan(prev.id)
                superseded_id = prev.id

        env_fp = sha256_canonical(
            {k: v.local_root_path for k, v in sorted(ctx.allowed_resource_bindings.items())}
        )
        plan_create = ExecutionPlanCreate(
            workflow_version_id=ver.id,
            environment_fingerprint=env_fp,
            required_permissions=required_permissions,
            expected_outputs=proposal.expected_outputs,
            steps=concrete_steps,
        )
        new_plan = self.domain_service.create_validated_execution_plan(
            profile_id=profile.id,
            payload=plan_create,
        )

        return AdaptiveOutcome(
            status="planned",
            workflow_version_id=ver.id,
            execution_plan_id=new_plan.id,
            plan_revision=new_plan.plan_revision,
            plan_hash=new_plan.plan_hash,
            superseded_plan_id=superseded_id,
            preferred_language=profile.preferred_language,
            resolved_paths_summary=resolved_summary,
        )
