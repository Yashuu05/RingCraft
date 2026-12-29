"""Adversarial unit tests for PermissionEvaluator, PlanValidator, ApprovalEvaluator, and PolicyEngine."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from alembic import command
from alembic.config import Config

from backend.core.config import Settings
from backend.core.database import dispose_database, init_database
from backend.domain.enums import (
    ApprovalType,
    ExecutionPlanStatus,
    HITLApprovalStatus,
    PermissionGrantStatus,
    PermissionOperation,
    RiskLevel,
    WorkflowSource,
)
from backend.domain.hashing import compute_action_fingerprint
from backend.domain.identifiers import utc_now
from backend.repositories import (
    ExecutionPlanRepository,
    HITLApprovalRepository,
    PermissionGrantRepository,
    UserProfileRepository,
    WorkflowRunRepository,
)
from backend.schemas.execution_plan import ExecutionPlanCreate, ExecutionPlanStepSchema
from backend.security.contracts import (
    EvaluationMode,
    PolicyDecisionType,
    PolicyReasonCode,
    ProposedAction,
)
from backend.security.policy_engine import DeterministicPolicyEngine
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.domain_service import WorkflowDomainService


def test_policy_engine_fail_closed_cloud_block_and_hard_deny_precedence(tmp_path: Path) -> None:
    ws = tmp_path / "Workspace"
    ws.mkdir()
    (ws / "notes.txt").write_text("hi", encoding="utf-8")
    (ws / ".env").write_text("SECRET=1", encoding="utf-8")

    engine = DeterministicPolicyEngine()
    bindings = {"workspace": TrustedResourceBinding(binding_key="workspace", local_root_path=str(ws))}

    # CLOUD mode hard-denied
    cloud_ctx = SecurityContext(
        application_mode="CLOUD",
        authenticated_local_profile_id="p1",
        workflow_version_id="v1",
        allowed_resource_bindings=bindings,
    )
    res_cloud = engine.evaluate_action(
        cloud_ctx,
        ProposedAction(action_identifier="read_folder_dir", parameters={"path": str(ws)}),
        EvaluationMode.PLANNING_ASSESSMENT,
    )
    assert res_cloud.decision == PolicyDecisionType.DENY
    assert res_cloud.reason_code == PolicyReasonCode.CLOUD_EXECUTION_BLOCKED

    # Firebase UID only hard-denied
    fb_ctx = SecurityContext(
        application_mode="LOCAL",
        authenticated_local_profile_id="p1",
        workflow_version_id="v1",
        allowed_resource_bindings=bindings,
        firebase_uid_only=True,
    )
    res_fb = engine.evaluate_action(
        fb_ctx,
        ProposedAction(action_identifier="read_folder_dir", parameters={"path": str(ws)}),
        EvaluationMode.PLANNING_ASSESSMENT,
    )
    assert res_fb.decision == PolicyDecisionType.DENY
    assert res_fb.reason_code == PolicyReasonCode.CLOUD_EXECUTION_BLOCKED

    # Unsupported action denied
    local_ctx = SecurityContext(
        application_mode="LOCAL",
        authenticated_local_profile_id="p1",
        workflow_version_id="v1",
        allowed_resource_bindings=bindings,
    )
    res_unk = engine.evaluate_action(
        local_ctx,
        ProposedAction(action_identifier="run_powershell_evil", parameters={}),
        EvaluationMode.PLANNING_ASSESSMENT,
    )
    assert res_unk.decision == PolicyDecisionType.DENY
    assert res_unk.reason_code == PolicyReasonCode.UNSUPPORTED_ACTION
