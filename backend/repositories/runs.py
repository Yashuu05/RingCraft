"""Repositories for WorkflowRun and StepExecution."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.domain.enums import (
    StepExecutionStatus,
    VerificationStatus,
    WorkflowRunStatus,
)
from backend.domain.exceptions import (
    CrossProfileMismatchError,
    DuplicateEntityError,
    EntityNotFoundError,
)
from backend.domain.identifiers import new_uuid, utc_now
from backend.domain.transitions import (
    STEP_EXECUTION_TRANSITIONS,
    WORKFLOW_RUN_TRANSITIONS,
    validate_transition,
)
from backend.models.execution_plan import ExecutionPlan, ExecutionPlanStep
from backend.models.step_execution import StepExecution
from backend.models.workflow_run import WorkflowRun


class WorkflowRunRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_pending_run(
        self,
        *,
        workflow_version_id: str,
        execution_plan_id: str,
        profile_id: str,
        idempotency_key: str,
        thread_id: str | None = None,
    ) -> WorkflowRun:
        plan = self.session.get(ExecutionPlan, execution_plan_id)
        if plan is None:
            raise EntityNotFoundError(f"ExecutionPlan '{execution_plan_id}' not found.")
        if plan.profile_id != profile_id or plan.workflow_version_id != workflow_version_id:
            raise CrossProfileMismatchError(
                "WorkflowRun profile_id and workflow_version_id must match the ExecutionPlan."
            )

        run = WorkflowRun(
            id=new_uuid(),
            workflow_version_id=workflow_version_id,
            execution_plan_id=execution_plan_id,
            profile_id=profile_id,
            thread_id=thread_id or f"thread_{new_uuid()}",
            status=WorkflowRunStatus.PENDING.value,
            idempotency_key=idempotency_key,
            plan_hash=plan.plan_hash,
        )
        self.session.add(run)
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise DuplicateEntityError(
                f"WorkflowRun with idempotency_key '{idempotency_key}' or thread_id already exists."
            ) from exc
        return run

    def get_run(self, run_id: str) -> WorkflowRun | None:
        return self.session.get(WorkflowRun, run_id)

    def require_run(self, run_id: str) -> WorkflowRun:
        run = self.get_run(run_id)
        if run is None:
            raise EntityNotFoundError(f"WorkflowRun '{run_id}' not found.")
        return run

    def list_runs(self, *, profile_id: str | None = None, limit: int = 50, offset: int = 0) -> list[WorkflowRun]:
        stmt = select(WorkflowRun)
        if profile_id is not None:
            stmt = stmt.where(WorkflowRun.profile_id == profile_id)
        stmt = stmt.order_by(WorkflowRun.created_at.desc()).limit(limit).offset(offset)
        return list(self.session.scalars(stmt))

    def transition_status(
        self,
        run_id: str,
        target: WorkflowRunStatus,
        *,
        failure_code: str | None = None,
        failure_summary: str | None = None,
    ) -> WorkflowRun:
        run = self.require_run(run_id)
        current = WorkflowRunStatus(run.status)
        validated = validate_transition("WorkflowRun", current, target, WORKFLOW_RUN_TRANSITIONS)
        run.status = validated.value
        now = utc_now()
        if validated == WorkflowRunStatus.RUNNING and run.started_at is None:
            run.started_at = now
        if validated in {
            WorkflowRunStatus.COMPLETED,
            WorkflowRunStatus.COMPLETED_WITH_ERRORS,
            WorkflowRunStatus.FAILED,
            WorkflowRunStatus.CANCELLED,
        } and run.completed_at is None:
            run.completed_at = now
        if failure_code is not None:
            run.failure_code = failure_code
        if failure_summary is not None:
            run.failure_summary = failure_summary
        self.session.flush()
        return run


class StepExecutionRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_attempt(
        self,
        *,
        workflow_run_id: str,
        execution_plan_step_id: str,
        attempt_number: int,
        idempotency_key: str,
        status: StepExecutionStatus = StepExecutionStatus.PENDING,
        verification_status: VerificationStatus = VerificationStatus.UNVERIFIED,
    ) -> StepExecution:
        run = self.session.get(WorkflowRun, workflow_run_id)
        if run is None:
            raise EntityNotFoundError(f"WorkflowRun '{workflow_run_id}' not found.")
        step = self.session.get(ExecutionPlanStep, execution_plan_step_id)
        if step is None:
            raise EntityNotFoundError(f"ExecutionPlanStep '{execution_plan_step_id}' not found.")
        if step.execution_plan_id != run.execution_plan_id:
            raise CrossProfileMismatchError(
                "StepExecution cannot reference a plan step outside its parent run's ExecutionPlan."
            )

        record = StepExecution(
            id=new_uuid(),
            workflow_run_id=workflow_run_id,
            execution_plan_step_id=execution_plan_step_id,
            attempt_number=attempt_number,
            status=status.value,
            verification_status=verification_status.value,
            idempotency_key=idempotency_key,
        )
        self.session.add(record)
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise DuplicateEntityError(
                f"Duplicate step execution attempt or idempotency_key '{idempotency_key}'."
            ) from exc
        return record

    def transition_status(self, step_exec_id: str, target: StepExecutionStatus) -> StepExecution:
        record = self.session.get(StepExecution, step_exec_id)
        if record is None:
            raise EntityNotFoundError(f"StepExecution '{step_exec_id}' not found.")
        current = StepExecutionStatus(record.status)
        validated = validate_transition("StepExecution", current, target, STEP_EXECUTION_TRANSITIONS)
        record.status = validated.value
        self.session.flush()
        return record

    def list_by_run(self, workflow_run_id: str) -> list[StepExecution]:
        stmt = (
            select(StepExecution)
            .where(StepExecution.workflow_run_id == workflow_run_id)
            .order_by(StepExecution.attempt_number.asc())
        )
        return list(self.session.scalars(stmt))
