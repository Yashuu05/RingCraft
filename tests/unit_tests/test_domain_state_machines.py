"""Unit tests for explicit domain state machines and illegal transition rejection."""

from __future__ import annotations

import pytest

from backend.domain.enums import (
    ExecutionPlanStatus,
    HITLApprovalStatus,
    PermissionGrantStatus,
    WorkflowRunStatus,
    WorkflowStatus,
)
from backend.domain.exceptions import InvalidStateTransitionError
from backend.domain.transitions import (
    EXECUTION_PLAN_TRANSITIONS,
    HITL_APPROVAL_TRANSITIONS,
    PERMISSION_GRANT_TRANSITIONS,
    WORKFLOW_RUN_TRANSITIONS,
    WORKFLOW_TRANSITIONS,
    validate_transition,
)


def test_workflow_run_legal_and_illegal_transitions() -> None:
    assert validate_transition(
        "WorkflowRun",
        WorkflowRunStatus.PENDING,
        WorkflowRunStatus.RUNNING,
        WORKFLOW_RUN_TRANSITIONS,
    ) == WorkflowRunStatus.RUNNING

    assert validate_transition(
        "WorkflowRun",
        WorkflowRunStatus.RUNNING,
        WorkflowRunStatus.AWAITING_APPROVAL,
        WORKFLOW_RUN_TRANSITIONS,
    ) == WorkflowRunStatus.AWAITING_APPROVAL

    # Terminal rollback state cannot transition back to RUNNING
    with pytest.raises(InvalidStateTransitionError):
        validate_transition(
            "WorkflowRun",
            WorkflowRunStatus.ROLLED_BACK,
            WorkflowRunStatus.RUNNING,
            WORKFLOW_RUN_TRANSITIONS,
        )


def test_terminal_approval_and_grant_protection() -> None:
    with pytest.raises(InvalidStateTransitionError):
        validate_transition(
            "HITLApproval",
            HITLApprovalStatus.REJECTED,
            HITLApprovalStatus.APPROVED,
            HITL_APPROVAL_TRANSITIONS,
        )

    with pytest.raises(InvalidStateTransitionError):
        validate_transition(
            "PermissionGrant",
            PermissionGrantStatus.REVOKED,
            PermissionGrantStatus.GRANTED,
            PERMISSION_GRANT_TRANSITIONS,
        )

    with pytest.raises(InvalidStateTransitionError):
        validate_transition(
            "ExecutionPlan",
            ExecutionPlanStatus.SUPERSEDED,
            ExecutionPlanStatus.APPROVED,
            EXECUTION_PLAN_TRANSITIONS,
        )

    assert validate_transition(
        "Workflow",
        WorkflowStatus.ACTIVE,
        WorkflowStatus.ACTIVE,
        WORKFLOW_TRANSITIONS,
        allow_idempotent=True,
    ) == WorkflowStatus.ACTIVE
