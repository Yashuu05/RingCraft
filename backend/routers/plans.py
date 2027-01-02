"""Authenticated local API routes for Plan Generation, Dry-Run Preview, Permission Consent, and Plan Approval."""

from __future__ import annotations

from collections.abc import Callable
import logging

from fastapi import APIRouter, Depends, Header, Request, Response, status
from sqlalchemy.orm import Session

from backend.core.api_security import require_local_api_auth
from backend.core.exceptions import RingCraftAPIError
from backend.core.lifecycle import get_db
from backend.domain.enums import (
    ExecutionPlanStatus,
    PermissionGrantStatus,
    PermissionOperation,
    ProfileStatus,
    RiskLevel,
)
from backend.domain.hashing import compute_execution_plan_hash, compute_grant_fingerprint
from backend.domain.identifiers import new_uuid
from backend.models import ExecutionPlan, ExecutionPlanStep, PermissionGrant, WorkflowVersion
from backend.repositories import (
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    UserProfileRepository,
    WorkflowVersionRepository,
)
from backend.schemas.dry_run import (
    ClarificationCandidateSchema,
    ClarificationItemSchema,
    DryRunPreviewResponse,
    DryRunRequest,
    PermissionConsentRequest,
    PermissionConsentResponse,
    PlanApprovalRequest,
    PlanApprovalResponse,
    PlanClarifyRequest,
    PlanGenerateRequest,
    PlanGenerateResponse,
    PlanGenerateScanSummary,
    PlanReplanRequest,
)
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.dry_run_service import DryRunService
from backend.workflow.adaptive_planner import AdaptiveWorkflowService
from backend.workflow.planner_service import DynamicPlannerService
from backend.workflow.response_schema import DynamicPlanProposal, ScannerResult
from backend.workflow.scanner_service import DeterministicScannerService

logger = logging.getLogger("ringcraft.plans")

router = APIRouter(
    prefix="/plans",
    tags=["Dry-Run & Consent"],
    dependencies=[Depends(require_local_api_auth)],
)


def _build_readonly_scan_auth(
    *,
    profile_id: str,
    bindings: list,
    allowed_bindings: dict[str, TrustedResourceBinding],
    req_id: str | None,
) -> tuple[SecurityContext, WorkflowVersion, ExecutionPlan, list[PermissionGrant], dict[str, str]]:
    """Construct transient in-memory READ-only authorization for DeterministicScannerService."""
    wf_ver_id = f"scan-ver-{new_uuid()}"
    plan_id = f"scan-plan-{new_uuid()}"
    step_keys_by_binding: dict[str, str] = {}
    manifest_requests: list[dict[str, str]] = []
    step_dicts: list[dict] = []
    step_models: list[ExecutionPlanStep] = []
    grants: list[PermissionGrant] = []

    for idx, binding in enumerate(bindings, start=1):
        b_key = binding.binding_key
        step_key = f"scan_{b_key}"
        step_keys_by_binding[b_key] = step_key
        manifest_requests.append(
            {
                "resource_reference": b_key,
                "operation": PermissionOperation.READ.value,
                "scope": f"{b_key}/**",
            }
        )
        params = {"path": binding.local_reference}
        refs = [b_key]
        step_dicts.append(
            {
                "step_key": step_key,
                "sequence_number": idx,
                "action": "read_folder_dir",
                "parameters": params,
                "resource_references": refs,
                "dependency_keys": [],
                "risk_level": RiskLevel.LOW.value,
                "approval_required": False,
                "expected_postconditions": [],
            }
        )
        step_models.append(
            ExecutionPlanStep(
                execution_plan_id=plan_id,
                step_key=step_key,
                sequence_number=idx,
                action="read_folder_dir",
                parameters=params,
                resource_references=refs,
                dependency_keys=[],
                risk_level=RiskLevel.LOW.value,
                approval_required=False,
                expected_postconditions=[],
            )
        )
        scope = f"{b_key}/**"
        grants.append(
            PermissionGrant(
                id=f"scan-grant-{new_uuid()}",
                profile_id=profile_id,
                workflow_version_id=wf_ver_id,
                execution_plan_id=plan_id,
                resource_reference=b_key,
                operation=PermissionOperation.READ.value,
                scope=scope,
                grant_fingerprint=compute_grant_fingerprint(
                    profile_id=profile_id,
                    workflow_version_id=wf_ver_id,
                    execution_plan_id=plan_id,
                    resource_reference=b_key,
                    operation=PermissionOperation.READ.value,
                    scope=scope,
                ),
                status=PermissionGrantStatus.GRANTED.value,
            )
        )

    plan_hash = compute_execution_plan_hash(
        workflow_version_id=wf_ver_id,
        profile_id=profile_id,
        plan_revision=1,
        environment_fingerprint="readonly-scan",
        required_permissions=manifest_requests,
        expected_outputs=[],
        steps=step_dicts,
    )
    wf_version = WorkflowVersion(
        id=wf_ver_id,
        workflow_id=f"scan-wf-{new_uuid()}",
        version_number=1,
        schema_version="1.0.0",
        goal_template="Read-only environment scan",
        workflow_definition={"steps": []},
        permission_manifest={"schema_version": "1.0.0", "requests": manifest_requests},
        content_hash=plan_hash,
        created_by_profile_id=profile_id,
    )
    exec_plan = ExecutionPlan(
        id=plan_id,
        workflow_version_id=wf_ver_id,
        profile_id=profile_id,
        plan_revision=1,
        environment_fingerprint="readonly-scan",
        required_permissions=manifest_requests,
        expected_outputs=[],
        plan_hash=plan_hash,
        status=ExecutionPlanStatus.APPROVED.value,
        steps=step_models,
    )
    context = SecurityContext(
        application_mode="LOCAL",
        authenticated_local_profile_id=profile_id,
        workflow_version_id=wf_ver_id,
        execution_plan_id=plan_id,
        plan_hash=plan_hash,
        allowed_resource_bindings=allowed_bindings,
        approved_scope_references=tuple(allowed_bindings.keys()),
        request_id=req_id,
    )
    return context, wf_version, exec_plan, grants, step_keys_by_binding


def get_llm_planner() -> Callable[[str], DynamicPlanProposal]:
    """Build the default structured-output LLM planner using RingflowAgents._build_model_chain."""

    def _invoke_planner(prompt: str) -> DynamicPlanProposal:
        try:
            from backend.workflow.agents import RingflowAgents
        except ImportError as exc:
            raise RingCraftAPIError(
                code="PLANNER_UNAVAILABLE",
                message="Planner LLM dependencies are not installed in this environment.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            ) from exc

        agents = RingflowAgents()
        primary_model, fallback_models = agents._build_model_chain(temperature=0.2)
        models = [m for m in [primary_model, *fallback_models] if not isinstance(m, str) and hasattr(m, "with_structured_output")]
        if not models:
            raise RingCraftAPIError(
                code="PLANNER_UNAVAILABLE",
                message="No LLM provider API key is configured for plan generation.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        for model in models:
            try:
                if type(model).__name__ == "ChatGroq":
                    structured = model.with_structured_output(DynamicPlanProposal, method="json_schema")
                else:
                    structured = model.with_structured_output(DynamicPlanProposal)
                result = structured.invoke(prompt)
                if isinstance(result, DynamicPlanProposal):
                    return result
                return DynamicPlanProposal.model_validate(result)
            except Exception:
                logger.warning("Planner model invocation failed; trying next fallback if available.")
                continue

        raise RingCraftAPIError(
            code="PLANNER_FAILED",
            message="Plan generation failed while invoking the planner model.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    return _invoke_planner


@router.post(
    "/generate",
    response_model=PlanGenerateResponse,
    summary="Scan environment and generate a persisted execution plan without executing it",
)
def generate_execution_plan(
    payload: PlanGenerateRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    llm_planner: Callable[[str], DynamicPlanProposal] = Depends(get_llm_planner),
    x_ringcraft_profile_id: str | None = Header(default=None, alias="X-RingCraft-Profile-Id"),
) -> PlanGenerateResponse:
    req_id = getattr(request.state, "request_id", None)

    profile = UserProfileRepository(db).get_by_id(payload.profile_id)
    if profile is None:
        raise RingCraftAPIError(
            code="PROFILE_NOT_FOUND",
            message="User profile was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if profile.status != ProfileStatus.ACTIVE:
        raise RingCraftAPIError(
            code="PROFILE_UNAUTHORIZED",
            message="User profile is disabled or unauthorized.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if x_ringcraft_profile_id is not None and x_ringcraft_profile_id.strip() != profile.id:
        raise RingCraftAPIError(
            code="PROFILE_UNAUTHORIZED",
            message="Authenticated profile does not own the requested profile.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    bindings = EnvironmentBindingRepository(db).list_by_profile(profile.id)
    if not bindings or any(not (b.local_reference or "").strip() for b in bindings):
        raise RingCraftAPIError(
            code="MISSING_ENVIRONMENT_CONFIG",
            message="Profile has no valid environment bindings configured.",
            status_code=getattr(
                status,
                "HTTP_422_UNPROCESSABLE_CONTENT",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            ),
        )

    allowed_bindings: dict[str, TrustedResourceBinding] = {}
    binding_labels: dict[str, str] = {}
    for binding in bindings:
        allowed_bindings[binding.binding_key] = TrustedResourceBinding(
            binding_key=binding.binding_key,
            local_root_path=binding.local_reference,
            resource_type=str(binding.resource_type.value if hasattr(binding.resource_type, "value") else binding.resource_type),
        )
        binding_labels[binding.binding_key] = binding.display_label or binding.binding_key

    context, scan_wf_ver, scan_plan, scan_grants, step_keys_by_binding = _build_readonly_scan_auth(
        profile_id=profile.id,
        bindings=bindings,
        allowed_bindings=allowed_bindings,
        req_id=req_id,
    )

    try:
        scanner_result, security_errors = DeterministicScannerService(session=db).scan_environment(
            context=context,
            required_inputs=payload.required_inputs or None,
            requested_paths=payload.requested_paths or None,
            binding_labels=binding_labels,
            workflow_version=scan_wf_ver,
            execution_plan=scan_plan,
            grants=scan_grants,
            step_keys_by_binding=step_keys_by_binding,
        )
    except RingCraftAPIError:
        raise
    except Exception as exc:
        logger.warning("Environment scan failed for profile=%s", profile.id)
        raise RingCraftAPIError(
            code="SCANNER_FAILED",
            message="Environment scan failed.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc

    if security_errors and not scanner_result.inventory.entries:
        raise RingCraftAPIError(
            code="SCAN_PERMISSION_DENIED",
            message="Environment scan was blocked by path or permission policy.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    try:
        outcome = DynamicPlannerService(session=db).generate_and_persist_plan(
            user_goal=payload.goal,
            scanner_result=scanner_result,
            context=context,
            llm_planner=llm_planner,
        )
    except RingCraftAPIError:
        raise
    except Exception as exc:
        logger.warning("Dynamic plan generation failed for profile=%s", profile.id)
        raise RingCraftAPIError(
            code="PLANNER_FAILED",
            message="Plan generation failed.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc

    scan_summary = _build_scan_summary(scanner_result)

    if outcome.status == "clarification_required":
        response.status_code = status.HTTP_200_OK
        return PlanGenerateResponse(
            status="clarification_required",
            profile_id=profile.id,
            scan_summary=scan_summary,
            clarification_requirements=list(outcome.clarification_requirements),
            clarification_items=_build_clarification_items(scanner_result),
            errors=list(outcome.errors),
        )

    if outcome.status == "rejected":
        raise RingCraftAPIError(
            code="PLAN_REJECTED",
            message=outcome.errors[0] if outcome.errors else "Generated plan was rejected by policy.",
            status_code=getattr(
                status,
                "HTTP_422_UNPROCESSABLE_CONTENT",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            ),
        )

    if outcome.status != "planned" or not outcome.execution_plan_id:
        if any(
            "Planner LLM dependencies" in err or "No LLM provider API key" in err
            for err in outcome.errors
        ):
            raise RingCraftAPIError(
                code="PLANNER_UNAVAILABLE",
                message="Planner LLM dependencies or provider API keys are not configured in this environment.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        logger.warning("Planner returned non-planned outcome status=%s for profile=%s", outcome.status, profile.id)
        raise RingCraftAPIError(
            code="PLANNER_FAILED",
            message="Plan generation failed.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    persisted_plan = ExecutionPlanRepository(db).get_plan(outcome.execution_plan_id)
    if persisted_plan is None:
        raise RingCraftAPIError(
            code="PLAN_PERSISTENCE_ERROR",
            message="Generated execution plan could not be verified in persistence.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    response.status_code = status.HTTP_201_CREATED
    return PlanGenerateResponse(
        status="planned",
        profile_id=profile.id,
        workflow_id=outcome.workflow_id,
        workflow_version_id=outcome.workflow_version_id,
        execution_plan_id=persisted_plan.id,
        plan_hash=persisted_plan.plan_hash,
        plan_status=persisted_plan.status,
        plan_revision=persisted_plan.plan_revision,
        step_count=len(outcome.execution_plan.steps) if outcome.execution_plan else 0,
        required_permissions_count=len(outcome.execution_plan.required_permissions) if outcome.execution_plan else 0,
        scan_summary=scan_summary,
        clarification_requirements=list(outcome.clarification_requirements),
        errors=list(outcome.errors),
    )


def _build_scan_summary(scanner_result: ScannerResult) -> PlanGenerateScanSummary:
    discovered = [
        f"{e.binding_key}/{e.relative_path}"
        for e in scanner_result.inventory.entries
        if e.item_type == "file"
    ]
    return PlanGenerateScanSummary(
        summary=scanner_result.scan_summary,
        available_inputs=list(scanner_result.available_inputs),
        discovered_files=discovered,
        missing_inputs=list(scanner_result.missing_inputs),
        ambiguous_inputs=list(scanner_result.ambiguous_inputs),
        blocked_sensitive_count=scanner_result.blocked_sensitive_count,
    )


def _build_clarification_items(scanner_result: ScannerResult) -> list[ClarificationItemSchema]:
    items: list[ClarificationItemSchema] = []
    for res in scanner_result.resolved_inputs:
        if res.status not in {"MISSING", "AMBIGUOUS"}:
            continue
        items.append(
            ClarificationItemSchema(
                input_name=res.input_name,
                status=res.status,
                evidence=res.evidence,
                candidates=[
                    ClarificationCandidateSchema(
                        binding_key=c.binding_key,
                        relative_path=c.relative_path,
                        name=c.name,
                        confidence=c.confidence,
                        match_reason=c.match_reason,
                    )
                    for c in res.candidates
                ],
            )
        )
    return items


def _scan_profile_environment(
    *,
    db: Session,
    profile_id: str,
    x_ringcraft_profile_id: str | None,
    req_id: str | None,
    required_inputs: list[str] | None,
    requested_paths: list[str] | None,
) -> tuple[str, SecurityContext, ScannerResult]:
    profile = UserProfileRepository(db).get_by_id(profile_id)
    if profile is None:
        raise RingCraftAPIError(
            code="PROFILE_NOT_FOUND",
            message="User profile was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if profile.status != ProfileStatus.ACTIVE:
        raise RingCraftAPIError(
            code="PROFILE_UNAUTHORIZED",
            message="User profile is disabled or unauthorized.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if x_ringcraft_profile_id is not None and x_ringcraft_profile_id.strip() != profile.id:
        raise RingCraftAPIError(
            code="PROFILE_UNAUTHORIZED",
            message="Authenticated profile does not own the requested profile.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    bindings = EnvironmentBindingRepository(db).list_by_profile(profile.id)
    if not bindings or any(not (b.local_reference or "").strip() for b in bindings):
        raise RingCraftAPIError(
            code="MISSING_ENVIRONMENT_CONFIG",
            message="Profile has no valid environment bindings configured.",
            status_code=getattr(
                status,
                "HTTP_422_UNPROCESSABLE_CONTENT",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            ),
        )

    allowed_bindings: dict[str, TrustedResourceBinding] = {}
    binding_labels: dict[str, str] = {}
    for binding in bindings:
        allowed_bindings[binding.binding_key] = TrustedResourceBinding(
            binding_key=binding.binding_key,
            local_root_path=binding.local_reference,
            resource_type=str(
                binding.resource_type.value
                if hasattr(binding.resource_type, "value")
                else binding.resource_type
            ),
        )
        binding_labels[binding.binding_key] = binding.display_label or binding.binding_key

    context, scan_wf_ver, scan_plan, scan_grants, step_keys_by_binding = _build_readonly_scan_auth(
        profile_id=profile.id,
        bindings=bindings,
        allowed_bindings=allowed_bindings,
        req_id=req_id,
    )

    try:
        scanner_result, security_errors = DeterministicScannerService(session=db).scan_environment(
            context=context,
            required_inputs=required_inputs or None,
            requested_paths=requested_paths or None,
            binding_labels=binding_labels,
            workflow_version=scan_wf_ver,
            execution_plan=scan_plan,
            grants=scan_grants,
            step_keys_by_binding=step_keys_by_binding,
        )
    except RingCraftAPIError:
        raise
    except Exception as exc:
        logger.warning("Environment scan failed for profile=%s", profile.id)
        raise RingCraftAPIError(
            code="SCANNER_FAILED",
            message="Environment scan failed.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc

    if security_errors and not scanner_result.inventory.entries:
        raise RingCraftAPIError(
            code="SCAN_PERMISSION_DENIED",
            message="Environment scan was blocked by path or permission policy.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    return profile.id, context, scanner_result


@router.post(
    "/clarify",
    response_model=PlanGenerateResponse,
    summary="Resolve missing/ambiguous scan clarifications and generate a persisted execution plan",
)
def clarify_and_generate_plan(
    payload: PlanClarifyRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    llm_planner: Callable[[str], DynamicPlanProposal] = Depends(get_llm_planner),
    x_ringcraft_profile_id: str | None = Header(default=None, alias="X-RingCraft-Profile-Id"),
) -> PlanGenerateResponse:
    req_id = getattr(request.state, "request_id", None)
    profile_id, context, scanner_result = _scan_profile_environment(
        db=db,
        profile_id=payload.profile_id,
        x_ringcraft_profile_id=x_ringcraft_profile_id,
        req_id=req_id,
        required_inputs=payload.required_inputs,
        requested_paths=payload.requested_paths,
    )

    adaptive = AdaptiveWorkflowService(session=db)
    resolved_scan, clar_errors = adaptive.resolve_clarifications(
        scanner_result,
        payload.clarifications,
    )
    if clar_errors:
        raise RingCraftAPIError(
            code="CLARIFICATION_REJECTED",
            message=clar_errors[0],
            status_code=getattr(
                status,
                "HTTP_422_UNPROCESSABLE_CONTENT",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            ),
        )

    scan_summary = _build_scan_summary(resolved_scan)

    if resolved_scan.missing_inputs or resolved_scan.ambiguous_inputs:
        response.status_code = status.HTTP_200_OK
        return PlanGenerateResponse(
            status="clarification_required",
            profile_id=profile_id,
            scan_summary=scan_summary,
            clarification_requirements=list(resolved_scan.clarification_requirements),
            clarification_items=_build_clarification_items(resolved_scan),
        )

    try:
        outcome = DynamicPlannerService(session=db).generate_and_persist_plan(
            user_goal=payload.goal,
            scanner_result=resolved_scan,
            context=context,
            llm_planner=llm_planner,
        )
    except RingCraftAPIError:
        raise
    except Exception as exc:
        logger.warning("Clarified plan generation failed for profile=%s", profile_id)
        raise RingCraftAPIError(
            code="PLANNER_FAILED",
            message="Plan generation failed.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc

    if outcome.status == "clarification_required":
        response.status_code = status.HTTP_200_OK
        return PlanGenerateResponse(
            status="clarification_required",
            profile_id=profile_id,
            scan_summary=scan_summary,
            clarification_requirements=list(outcome.clarification_requirements),
            clarification_items=_build_clarification_items(resolved_scan),
            errors=list(outcome.errors),
        )

    if outcome.status == "rejected":
        raise RingCraftAPIError(
            code="PLAN_REJECTED",
            message=outcome.errors[0] if outcome.errors else "Generated plan was rejected by policy.",
            status_code=getattr(
                status,
                "HTTP_422_UNPROCESSABLE_CONTENT",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            ),
        )

    if outcome.status != "planned" or not outcome.execution_plan_id:
        raise RingCraftAPIError(
            code="PLANNER_FAILED",
            message="Plan generation failed.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    persisted_plan = ExecutionPlanRepository(db).get_plan(outcome.execution_plan_id)
    if persisted_plan is None:
        raise RingCraftAPIError(
            code="PLAN_PERSISTENCE_ERROR",
            message="Generated execution plan could not be verified in persistence.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    response.status_code = status.HTTP_201_CREATED
    return PlanGenerateResponse(
        status="planned",
        profile_id=profile_id,
        workflow_id=outcome.workflow_id,
        workflow_version_id=outcome.workflow_version_id,
        execution_plan_id=persisted_plan.id,
        plan_hash=persisted_plan.plan_hash,
        plan_status=persisted_plan.status,
        plan_revision=persisted_plan.plan_revision,
        step_count=len(outcome.execution_plan.steps) if outcome.execution_plan else 0,
        required_permissions_count=len(outcome.execution_plan.required_permissions) if outcome.execution_plan else 0,
        scan_summary=scan_summary,
    )


@router.post(
    "/replan",
    response_model=PlanGenerateResponse,
    summary="Safely replan on missing resources or destination collisions without auto-approving",
)
def replan_execution_plan(
    payload: PlanReplanRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    llm_planner: Callable[[str], DynamicPlanProposal] = Depends(get_llm_planner),
    x_ringcraft_profile_id: str | None = Header(default=None, alias="X-RingCraft-Profile-Id"),
) -> PlanGenerateResponse:
    req_id = getattr(request.state, "request_id", None)
    existing_plan = ExecutionPlanRepository(db).get_plan(payload.execution_plan_id)
    if existing_plan is None:
        raise RingCraftAPIError(
            code="EXECUTION_PLAN_NOT_FOUND",
            message="Execution plan was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if existing_plan.profile_id != payload.profile_id:
        raise RingCraftAPIError(
            code="PROFILE_UNAUTHORIZED",
            message="Execution plan does not belong to the requested profile.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    profile_id, context, scanner_result = _scan_profile_environment(
        db=db,
        profile_id=payload.profile_id,
        x_ringcraft_profile_id=x_ringcraft_profile_id,
        req_id=req_id,
        required_inputs=None,
        requested_paths=None,
    )

    ver = WorkflowVersionRepository(db).require_version(existing_plan.workflow_version_id)
    adaptive = AdaptiveWorkflowService(session=db)

    planner_service = DynamicPlannerService(session=db)

    def _llm_adapter(_summary: str, _profile, _prefs, scan: ScannerResult) -> DynamicPlanProposal:
        prompt = planner_service.build_planner_prompt(
            user_goal=ver.goal_template,
            scanner_result=scan,
        )
        return llm_planner(prompt)

    outcome = adaptive.adapt_and_plan_for_profile(
        profile_id=profile_id,
        workflow_version_id=ver.id,
        scanner_result=scanner_result,
        llm_adapter=_llm_adapter,
        clarifications=payload.clarifications,
        replan_attempt=payload.replan_attempt,
    )

    scan_summary = _build_scan_summary(scanner_result)

    if outcome.status == "clarification_required":
        response.status_code = status.HTTP_200_OK
        return PlanGenerateResponse(
            status="clarification_required",
            profile_id=profile_id,
            workflow_version_id=ver.id,
            scan_summary=scan_summary,
            clarification_requirements=list(outcome.clarification_requirements),
            clarification_items=_build_clarification_items(scanner_result),
            errors=list(outcome.errors),
        )

    if outcome.status == "replan_limit_exceeded":
        raise RingCraftAPIError(
            code="REPLAN_LIMIT_EXCEEDED",
            message=outcome.errors[0] if outcome.errors else "Exceeded maximum replanning attempts.",
            status_code=getattr(
                status,
                "HTTP_422_UNPROCESSABLE_CONTENT",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            ),
        )

    if outcome.status == "rejected":
        raise RingCraftAPIError(
            code="PLAN_REJECTED",
            message=outcome.errors[0] if outcome.errors else "Replanned execution plan was rejected by policy.",
            status_code=getattr(
                status,
                "HTTP_422_UNPROCESSABLE_CONTENT",
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            ),
        )

    if outcome.status != "planned" or not outcome.execution_plan_id:
        raise RingCraftAPIError(
            code="PLANNER_FAILED",
            message="Replanning failed.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    persisted_plan = ExecutionPlanRepository(db).get_plan(outcome.execution_plan_id)
    if persisted_plan is None:
        raise RingCraftAPIError(
            code="PLAN_PERSISTENCE_ERROR",
            message="Replanned execution plan could not be verified in persistence.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    response.status_code = status.HTTP_201_CREATED
    return PlanGenerateResponse(
        status="planned",
        profile_id=profile_id,
        workflow_id=ver.workflow_id,
        workflow_version_id=ver.id,
        execution_plan_id=persisted_plan.id,
        plan_hash=persisted_plan.plan_hash,
        plan_status=persisted_plan.status,
        plan_revision=persisted_plan.plan_revision,
        superseded_plan_id=outcome.superseded_plan_id,
        step_count=len(persisted_plan.steps),
        required_permissions_count=len(persisted_plan.required_permissions),
        scan_summary=scan_summary,
    )


@router.post("/dry-run", response_model=DryRunPreviewResponse, summary="Preview execution plan without mutations")
def dry_run_plan(
    payload: DryRunRequest,
    db: Session = Depends(get_db),
) -> DryRunPreviewResponse:
    return DryRunService(db).preview_plan(
        profile_id=payload.profile_id,
        execution_plan_id=payload.execution_plan_id,
    )


@router.post("/consent", response_model=PermissionConsentResponse, summary="Record explicit permission consent")
def grant_plan_consent(
    payload: PermissionConsentRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PermissionConsentResponse:
    req_id = getattr(request.state, "request_id", None)
    return DryRunService(db).record_permission_consent(payload, request_id=req_id)


@router.post("/approve", response_model=PlanApprovalResponse, summary="Approve exact previewed execution plan")
def approve_execution_plan(
    payload: PlanApprovalRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> PlanApprovalResponse:
    req_id = getattr(request.state, "request_id", None)
    return DryRunService(db).approve_plan(payload, request_id=req_id)
