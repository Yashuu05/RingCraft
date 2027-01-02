"""Phase 08 Dynamic Planner Service: converts natural-language intent + ScannerResult into
portable workflow definitions and validated, environment-specific draft execution plans."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.domain.enums import WorkflowSource
from backend.domain.hashing import sha256_canonical
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.schemas.workflow import PortableWorkflowDefinition
from backend.security.contracts import PolicyDecisionType, ProposedAction
from backend.security.operation_policy import OperationPolicy
from backend.security.path_policy import PathPolicyGuard
from backend.security.security_context import SecurityContext
from backend.services.domain_service import WorkflowDomainService
from backend.workflow.guarded_tools import TOOL_INPUT_SCHEMAS
from backend.workflow.response_schema import DynamicPlanProposal, ScannerResult

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_.-]+)\}")


class PlannerOutcome(BaseModel):
    """Structured result from DynamicPlannerService (read-only planning)."""

    status: Literal["planned", "clarification_required", "rejected", "failed"]
    workflow_id: str | None = None
    workflow_version_id: str | None = None
    execution_plan_id: str | None = None
    plan_hash: str | None = None
    portable_definition: PortableWorkflowDefinition | None = None
    execution_plan: ExecutionPlanCreate | None = None
    clarification_requirements: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


def _resolve_symbolic_value(value: Any, context: SecurityContext, *, key_name: str = "") -> Any:
    """Resolve `{binding_key}` placeholders into concrete local paths from SecurityContext."""
    if isinstance(value, str):
        if key_name in ("content", "pattern"):
            return value
        def _sub(match: re.Match[str]) -> str:
            key = match.group(1)
            binding = context.allowed_resource_bindings.get(key)
            if binding is None:
                raise ValueError(f"Unknown symbolic binding '{key}'.")
            return binding.local_root_path.rstrip("/\\")

        return _PLACEHOLDER_RE.sub(_sub, value)
    if isinstance(value, list):
        return [_resolve_symbolic_value(v, context, key_name=key_name) for v in value]
    if isinstance(value, dict):
        return {k: _resolve_symbolic_value(v, context, key_name=str(k)) for k, v in value.items()}
    return value


class DynamicPlannerService:
    """
    Generates portable workflows and validated draft execution plans without
    auto-approving plans, auto-granting permissions, or executing tools.
    """

    def __init__(
        self,
        *,
        session: Session,
        path_guard: PathPolicyGuard | None = None,
    ) -> None:
        self.session = session
        self.path_guard = path_guard or PathPolicyGuard()
        self.operation_policy = OperationPolicy(self.path_guard)
        self.domain_service = WorkflowDomainService(session)

    def build_planner_prompt(
        self,
        *,
        user_goal: str,
        scanner_result: ScannerResult,
    ) -> str:
        """Build a sanitised prompt containing symbolic inventory and available 14 tools."""
        tool_params = {
            name: list(schema.model_fields.keys())
            for name, schema in sorted(TOOL_INPUT_SCHEMAS.items())
        }
        return (
            f"User Goal: {user_goal}\n"
            f"Tool Parameter Schemas: {json.dumps(tool_params)}\n"
            f"Symbolic Bindings: {json.dumps(scanner_result.inventory.environment_bindings)}\n"
            f"Discovered Artifacts: {json.dumps(scanner_result.inventory.project_artifacts)}\n"
            f"Resolved Inputs: {json.dumps([r.model_dump() for r in scanner_result.resolved_inputs])}\n"
            "Rules:\n"
            "- Return a structured DynamicPlanProposal.\n"
            "- In `parameters`, use `{binding_key}/relative/path` placeholders ONLY in path fields, and exact field names from Tool Parameter Schemas.\n"
            "- Do NOT use `{...}` placeholders inside `content` strings.\n"
            "- In `resource_references`, include ONLY bare binding keys (e.g. `[\"workspace\"]`), NOT file paths or braces."
        )

    def generate_and_persist_plan(
        self,
        *,
        user_goal: str,
        scanner_result: ScannerResult,
        context: SecurityContext,
        llm_planner: Callable[[str], DynamicPlanProposal],
    ) -> PlannerOutcome:
        # 1. Clarification gate for missing or ambiguous scanner inputs
        if scanner_result.missing_inputs or scanner_result.ambiguous_inputs:
            return PlannerOutcome(
                status="clarification_required",
                clarification_requirements=list(scanner_result.clarification_requirements),
            )

        # 2. Invoke LLM planner safely (never fabricate plans on failure)
        prompt = self.build_planner_prompt(user_goal=user_goal, scanner_result=scanner_result)
        try:
            proposal = llm_planner(prompt)
            if proposal is None or not proposal.steps:
                return PlannerOutcome(
                    status="failed",
                    errors=["Planner returned an empty or null plan proposal."],
                )
        except Exception as exc:
            return PlannerOutcome(
                status="failed",
                errors=[f"LLM planner invocation failed: {exc}"],
            )

        # 3. Validate each step against 14-tool registry, typed schemas & security policies
        concrete_steps: list[ExecutionPlanStepSchema] = []
        required_permissions: list[dict[str, Any]] = []
        used_bindings: set[str] = set()
        validation_errors: list[str] = []

        for step in proposal.steps:
            spec = self.operation_policy.get_spec(step.action)
            schema_cls = TOOL_INPUT_SCHEMAS.get(step.action)
            if spec is None or schema_cls is None:
                validation_errors.append(f"Unsupported action '{step.action}' in step '{step.step_key}'.")
                continue

            normalized_refs: list[str] = []
            for raw_ref in step.resource_references:
                ref = raw_ref.strip().strip("{}")
                if ref not in context.allowed_resource_bindings:
                    validation_errors.append(f"Invalid resource reference '{raw_ref}' in step '{step.step_key}'.")
                else:
                    used_bindings.add(ref)
                    normalized_refs.append(ref)

            try:
                resolved_params = _resolve_symbolic_value(step.parameters, context)
                schema_cls(**resolved_params)
            except Exception as exc:
                validation_errors.append(f"Invalid parameters in step '{step.step_key}': {exc}")
                continue

            dec, code, msg, _ = self.operation_policy.validate_paths_and_operation(
                ProposedAction(
                    action_identifier=step.action,
                    step_key=step.step_key,
                    parameters=resolved_params,
                    resource_references=normalized_refs,
                ),
                context.allowed_resource_bindings,
            )
            if dec != PolicyDecisionType.ALLOW:
                validation_errors.append(f"Security policy rejected step '{step.step_key}' [{code.value}]: {msg}")
                continue

            for op in spec.required_operations:
                for ref in normalized_refs:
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
                    resource_references=normalized_refs,
                    dependency_keys=list(step.dependency_keys),
                    reasoning_summary=step.reasoning_summary,
                    risk_level=spec.risk_level,
                    approval_required=spec.requires_action_approval,
                    expected_postconditions=list(step.expected_postconditions),
                )
            )

        if validation_errors:
            return PlannerOutcome(status="rejected", errors=validation_errors)

        # 4. Build portable workflow definition (symbolic only, no absolute paths)
        try:
            portable = PortableWorkflowDefinition(
                schema_version="1.0.0",
                name=proposal.workflow_name,
                description=proposal.goal_summary,
                category="automation",
                goal_template=user_goal,
                required_binding_keys=sorted(used_bindings),
                steps_template=[s.model_dump() for s in proposal.steps],
                permission_manifest={"schema_version": "1.0.0", "requests": required_permissions},
                supported_languages=["en", "hi"],
            )
            env_fp = sha256_canonical(
                {k: v.local_root_path for k, v in sorted(context.allowed_resource_bindings.items())}
            )
            plan_create = ExecutionPlanCreate(
                workflow_version_id="pending",
                environment_fingerprint=env_fp,
                required_permissions=required_permissions,
                expected_outputs=proposal.expected_outputs,
                steps=concrete_steps,
            )
        except Exception as exc:
            return PlannerOutcome(status="rejected", errors=[f"Plan contract validation failed: {exc}"])

        # 5. Persist draft workflow, v1, and draft execution plan (NO auto-approval or grants)
        wf, ver = self.domain_service.create_workflow_with_initial_version(
            owner_profile_id=context.authenticated_local_profile_id,
            name=portable.name,
            description=portable.description,
            category=portable.category,
            source=WorkflowSource.USER_CREATED,
            schema_version=portable.schema_version,
            goal_template=portable.goal_template,
            workflow_definition={
                "required_binding_keys": portable.required_binding_keys,
                "steps_template": portable.steps_template,
            },
            permission_manifest=portable.permission_manifest,
            supported_languages=portable.supported_languages,
        )
        plan_create_bound = plan_create.model_copy(update={"workflow_version_id": ver.id})
        plan = self.domain_service.create_validated_execution_plan(
            profile_id=context.authenticated_local_profile_id,
            payload=plan_create_bound,
        )

        return PlannerOutcome(
            status="planned",
            workflow_id=wf.id,
            workflow_version_id=ver.id,
            execution_plan_id=plan.id,
            plan_hash=plan.plan_hash,
            portable_definition=portable,
            execution_plan=plan_create_bound,
        )
