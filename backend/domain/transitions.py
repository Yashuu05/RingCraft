"""Explicit domain state machines and transition validators."""

from __future__ import annotations

from enum import Enum
from typing import TypeVar

from backend.domain.enums import (
    ExecutionPlanStatus,
    HITLApprovalStatus,
    PermissionGrantStatus,
    RollbackSnapshotStatus,
    StepExecutionStatus,
    TransactionJournalStatus,
    WorkflowRunStatus,
    WorkflowStatus,
)
from backend.domain.exceptions import InvalidStateTransitionError

E = TypeVar("E", bound=Enum)

WORKFLOW_TRANSITIONS: dict[WorkflowStatus, set[WorkflowStatus]] = {
    WorkflowStatus.DRAFT: {WorkflowStatus.ACTIVE, WorkflowStatus.ARCHIVED},
    WorkflowStatus.ACTIVE: {WorkflowStatus.ARCHIVED},
    WorkflowStatus.ARCHIVED: set(),
}

EXECUTION_PLAN_TRANSITIONS: dict[ExecutionPlanStatus, set[ExecutionPlanStatus]] = {
    ExecutionPlanStatus.DRAFT: {
        ExecutionPlanStatus.PENDING_APPROVAL,
        ExecutionPlanStatus.APPROVED,
        ExecutionPlanStatus.REJECTED,
        ExecutionPlanStatus.SUPERSEDED,
        ExecutionPlanStatus.EXPIRED,
    },
    ExecutionPlanStatus.PENDING_APPROVAL: {
        ExecutionPlanStatus.APPROVED,
        ExecutionPlanStatus.REJECTED,
        ExecutionPlanStatus.SUPERSEDED,
        ExecutionPlanStatus.EXPIRED,
    },
    ExecutionPlanStatus.APPROVED: {
        ExecutionPlanStatus.SUPERSEDED,
        ExecutionPlanStatus.EXPIRED,
    },
    ExecutionPlanStatus.REJECTED: {ExecutionPlanStatus.SUPERSEDED},
    ExecutionPlanStatus.SUPERSEDED: set(),
    ExecutionPlanStatus.EXPIRED: {ExecutionPlanStatus.SUPERSEDED},
}

WORKFLOW_RUN_TRANSITIONS: dict[WorkflowRunStatus, set[WorkflowRunStatus]] = {
    WorkflowRunStatus.PENDING: {
        WorkflowRunStatus.RUNNING,
        WorkflowRunStatus.CANCELLATION_REQUESTED,
        WorkflowRunStatus.CANCELLED,
        WorkflowRunStatus.FAILED,
    },
    WorkflowRunStatus.RUNNING: {
        WorkflowRunStatus.AWAITING_APPROVAL,
        WorkflowRunStatus.COMPLETED,
        WorkflowRunStatus.COMPLETED_WITH_ERRORS,
        WorkflowRunStatus.FAILED,
        WorkflowRunStatus.CANCELLATION_REQUESTED,
    },
    WorkflowRunStatus.AWAITING_APPROVAL: {
        WorkflowRunStatus.RUNNING,
        WorkflowRunStatus.FAILED,
        WorkflowRunStatus.CANCELLATION_REQUESTED,
    },
    WorkflowRunStatus.CANCELLATION_REQUESTED: {
        WorkflowRunStatus.CANCELLED,
        WorkflowRunStatus.FAILED,
    },
    # Eligible terminal execution states may enter rollback lifecycle
    WorkflowRunStatus.COMPLETED: {WorkflowRunStatus.ROLLBACK_PENDING},
    WorkflowRunStatus.COMPLETED_WITH_ERRORS: {WorkflowRunStatus.ROLLBACK_PENDING},
    WorkflowRunStatus.FAILED: {WorkflowRunStatus.ROLLBACK_PENDING},
    WorkflowRunStatus.CANCELLED: {WorkflowRunStatus.ROLLBACK_PENDING},
    WorkflowRunStatus.ROLLBACK_PENDING: {
        WorkflowRunStatus.ROLLING_BACK,
        WorkflowRunStatus.ROLLBACK_FAILED,
    },
    WorkflowRunStatus.ROLLING_BACK: {
        WorkflowRunStatus.ROLLED_BACK,
        WorkflowRunStatus.ROLLBACK_FAILED,
    },
    WorkflowRunStatus.ROLLED_BACK: set(),
    WorkflowRunStatus.ROLLBACK_FAILED: {WorkflowRunStatus.ROLLBACK_PENDING},
}

STEP_EXECUTION_TRANSITIONS: dict[StepExecutionStatus, set[StepExecutionStatus]] = {
    StepExecutionStatus.PENDING: {
        StepExecutionStatus.RUNNING,
        StepExecutionStatus.SKIPPED,
        StepExecutionStatus.BLOCKED,
        StepExecutionStatus.CANCELLED,
    },
    StepExecutionStatus.RUNNING: {
        StepExecutionStatus.AWAITING_APPROVAL,
        StepExecutionStatus.SUCCEEDED,
        StepExecutionStatus.FAILED,
        StepExecutionStatus.BLOCKED,
        StepExecutionStatus.CANCELLED,
    },
    StepExecutionStatus.AWAITING_APPROVAL: {
        StepExecutionStatus.RUNNING,
        StepExecutionStatus.FAILED,
        StepExecutionStatus.BLOCKED,
        StepExecutionStatus.CANCELLED,
    },
    StepExecutionStatus.SUCCEEDED: {StepExecutionStatus.ROLLED_BACK},
    StepExecutionStatus.FAILED: set(),
    StepExecutionStatus.SKIPPED: set(),
    StepExecutionStatus.BLOCKED: set(),
    StepExecutionStatus.CANCELLED: set(),
    StepExecutionStatus.ROLLED_BACK: set(),
}

PERMISSION_GRANT_TRANSITIONS: dict[PermissionGrantStatus, set[PermissionGrantStatus]] = {
    PermissionGrantStatus.PENDING: {
        PermissionGrantStatus.GRANTED,
        PermissionGrantStatus.DENIED,
        PermissionGrantStatus.EXPIRED,
    },
    PermissionGrantStatus.GRANTED: {
        PermissionGrantStatus.REVOKED,
        PermissionGrantStatus.EXPIRED,
    },
    PermissionGrantStatus.DENIED: set(),
    PermissionGrantStatus.REVOKED: set(),
    PermissionGrantStatus.EXPIRED: set(),
}

HITL_APPROVAL_TRANSITIONS: dict[HITLApprovalStatus, set[HITLApprovalStatus]] = {
    HITLApprovalStatus.PENDING: {
        HITLApprovalStatus.APPROVED,
        HITLApprovalStatus.REJECTED,
        HITLApprovalStatus.EXPIRED,
        HITLApprovalStatus.CANCELLED,
    },
    HITLApprovalStatus.APPROVED: set(),
    HITLApprovalStatus.REJECTED: set(),
    HITLApprovalStatus.EXPIRED: set(),
    HITLApprovalStatus.CANCELLED: set(),
}

TRANSACTION_JOURNAL_TRANSITIONS: dict[TransactionJournalStatus, set[TransactionJournalStatus]] = {
    TransactionJournalStatus.PREPARED: {
        TransactionJournalStatus.APPLIED,
        TransactionJournalStatus.FAILED,
        TransactionJournalStatus.REVERTED,
    },
    TransactionJournalStatus.APPLIED: {
        TransactionJournalStatus.REVERTED,
        TransactionJournalStatus.REVERT_FAILED,
    },
    TransactionJournalStatus.FAILED: {TransactionJournalStatus.REVERTED},
    TransactionJournalStatus.REVERTED: set(),
    TransactionJournalStatus.REVERT_FAILED: {TransactionJournalStatus.REVERTED},
}

ROLLBACK_SNAPSHOT_TRANSITIONS: dict[RollbackSnapshotStatus, set[RollbackSnapshotStatus]] = {
    RollbackSnapshotStatus.CAPTURED: {
        RollbackSnapshotStatus.RESTORED,
        RollbackSnapshotStatus.RESTORE_FAILED,
    },
    RollbackSnapshotStatus.RESTORED: set(),
    RollbackSnapshotStatus.RESTORE_FAILED: {RollbackSnapshotStatus.RESTORED},
    RollbackSnapshotStatus.NON_REVERSIBLE: set(),
}


def validate_transition(
    entity_name: str,
    current: E,
    target: E,
    transitions: dict[E, set[E]],
    *,
    allow_idempotent: bool = True,
) -> E:
    """Validate a lifecycle transition and return target state or raise InvalidStateTransitionError."""
    if current == target:
        if allow_idempotent:
            return target
        raise InvalidStateTransitionError(entity_name, str(current), str(target))

    allowed = transitions.get(current, set())
    if target not in allowed:
        raise InvalidStateTransitionError(entity_name, str(current), str(target))
    return target
