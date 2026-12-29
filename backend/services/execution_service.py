"""Phase 11 Controlled Workflow Execution & Persistent HITL Service."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.exceptions import RingCraftAPIError
from backend.domain.enums import (
    ApprovalType,
    AuditEventType,
    AuditSeverity,
    ExecutionPlanStatus,
    HITLApprovalStatus,
    StepExecutionStatus,
    TransactionJournalStatus,
    VerificationStatus,
    WorkflowRunStatus,
)
from backend.domain.exceptions import ApprovalConflictError, CrossProfileMismatchError
from backend.domain.hashing import compute_action_fingerprint
from backend.domain.identifiers import ensure_utc, utc_now
from backend.models.hitl_approval import HITLApproval
from backend.models.step_execution import StepExecution
from backend.models.workflow_run import WorkflowRun
from backend.repositories import (
    AuditLogRepository,
    EnvironmentBindingRepository,
    ExecutionPlanRepository,
    HITLApprovalRepository,
    PermissionGrantRepository,
    StepExecutionRepository,
    TransactionJournalRepository,
    WorkflowRunRepository,
    WorkflowVersionRepository,
)
from backend.schemas.approval import HITLApprovalRead
from backend.schemas.execution import (
    RunApprovalDecisionRequest,
    RunCancelRequest,
    RunRollbackRequest,
    RunStepStatusRead,
    StartRunRequest,
    WorkflowRunDetailResponse,
)
from backend.security.contracts import PolicyReasonCode, ProposedAction
from backend.security.operation_policy import OperationPolicy
from backend.security.path_policy import PathPolicyGuard
from backend.security.security_context import SecurityContext, TrustedResourceBinding
from backend.services.domain_service import WorkflowDomainService
from backend.services.dry_run_service import DryRunService
from backend.services.rollback_service import RollbackResult, RollbackService
from backend.workflow.guarded_tools import GuardedToolDispatcher


class ControlledExecutionService:
    """
    Executes only exact, approved ExecutionPlans in dependency order via GuardedToolDispatcher,
    with persistent HITL pause/resume, idempotency, and restart reconciliation.
    """

    def __init__(
        self,
        session: Session,
        *,
        undo_root: Path | None = None,
        allow_destructive_execution: bool = False,
    ) -> None:
        self.session = session
        self.undo_root = undo_root
        self.allow_destructive_execution = allow_destructive_execution
        self.path_guard = PathPolicyGuard()
        self.operation_policy = OperationPolicy(self.path_guard)
        self.dry_run = DryRunService(session, self.path_guard)
        self.domain_service = WorkflowDomainService(session)
        self.plans = ExecutionPlanRepository(session)
        self.versions = WorkflowVersionRepository(session)
        self.bindings = EnvironmentBindingRepository(session)
        self.grants = PermissionGrantRepository(session)
        self.runs = WorkflowRunRepository(session)
        self.step_execs = StepExecutionRepository(session)
        self.approvals = HITLApprovalRepository(session)
        self.journals = TransactionJournalRepository(session)
        self.audit = AuditLogRepository(session)

    def _build_context(self, run: WorkflowRun, *, request_id: str | None = None) -> SecurityContext:
        rows = self.bindings.list_by_profile(run.profile_id)
        binding_map = {
            b.binding_key: TrustedResourceBinding(
                binding_key=b.binding_key,
                local_root_path=b.local_reference,
                resource_type=b.resource_type,
            )
            for b in rows
        }
        return SecurityContext(
            application_mode="LOCAL",
            authenticated_local_profile_id=run.profile_id,
            workflow_version_id=run.workflow_version_id,
            execution_plan_id=run.execution_plan_id,
            plan_hash=run.plan_hash,
            workflow_run_id=run.id,
            allowed_resource_bindings=binding_map,
            request_id=request_id,
        )

    def _get_run_and_verify_profile(self, run_id: str, profile_id: str) -> WorkflowRun:
        run = self.runs.get_run(run_id)
        if run is None or run.profile_id != profile_id:
            raise RingCraftAPIError("NOT_FOUND", "Workflow run not found.", status.HTTP_404_NOT_FOUND)
        return run

    def get_run_detail(self, *, run_id: str, profile_id: str) -> WorkflowRunDetailResponse:
        run = self._get_run_and_verify_profile(run_id, profile_id)
        plan = self.plans.require_plan(run.execution_plan_id)
        step_map = {s.id: s for s in plan.steps}
        attempts = self.step_execs.list_by_run(run.id)

        step_reads = [
            RunStepStatusRead(
                step_execution_id=a.id,
                step_key=step_map[a.execution_plan_step_id].step_key,
                sequence_number=step_map[a.execution_plan_step_id].sequence_number,
                action=step_map[a.execution_plan_step_id].action,
                attempt_number=a.attempt_number,
                status=StepExecutionStatus(a.status),
                verification_status=VerificationStatus(a.verification_status),
                error_code=a.error_code,
                error_summary=a.error_summary,
                result_metadata=a.result_metadata or {},
            )
            for a in sorted(attempts, key=lambda x: step_map[x.execution_plan_step_id].sequence_number)
        ]
        pending_aprs = [
            HITLApprovalRead.model_validate(apr)
            for apr in self.approvals.list_pending(run.id)
        ]
        return WorkflowRunDetailResponse(
            run_id=run.id,
            workflow_version_id=run.workflow_version_id,
            execution_plan_id=run.execution_plan_id,
            profile_id=run.profile_id,
            thread_id=run.thread_id,
            status=WorkflowRunStatus(run.status),
            plan_hash=run.plan_hash,
            idempotency_key=run.idempotency_key,
            started_at=run.started_at,
            completed_at=run.completed_at,
            failure_code=run.failure_code,
            failure_summary=run.failure_summary,
            steps=step_reads,
            pending_approvals=pending_aprs,
        )

    def list_pending_approvals(self, *, run_id: str, profile_id: str) -> list[HITLApprovalRead]:
        run = self._get_run_and_verify_profile(run_id, profile_id)
        return [HITLApprovalRead.model_validate(a) for a in self.approvals.list_pending(run.id)]

    def start_run(
        self,
        payload: StartRunRequest,
        *,
        request_id: str | None = None,
    ) -> WorkflowRunDetailResponse:
        # 1. Idempotency check
        existing = self.session.scalar(
            select(WorkflowRun).where(WorkflowRun.idempotency_key == payload.idempotency_key)
        )
        if existing is not None:
            if existing.profile_id != payload.profile_id or existing.execution_plan_id != payload.execution_plan_id:
                raise RingCraftAPIError("CONFLICT", "Idempotency key already used for another run.", status.HTTP_409_CONFLICT)
            return self.get_run_detail(run_id=existing.id, profile_id=payload.profile_id)

        # 2. Strict pre-run validation via DryRunService
        preview = self.dry_run.preview_plan(
            profile_id=payload.profile_id,
            execution_plan_id=payload.execution_plan_id,
        )
        if preview.plan_status != ExecutionPlanStatus.APPROVED:
            raise RingCraftAPIError(
                PolicyReasonCode.PLAN_NOT_APPROVED.value,
                "Execution plan must be APPROVED before running.",
                status.HTTP_409_CONFLICT,
            )
        if preview.plan_hash != payload.expected_plan_hash:
            raise RingCraftAPIError(
                PolicyReasonCode.PLAN_HASH_MISMATCH.value,
                "Plan hash mismatch.",
                status.HTTP_409_CONFLICT,
            )
        if preview.environment_changed or not preview.can_approve:
            raise RingCraftAPIError(
                PolicyReasonCode.PERMISSION_MISSING.value,
                "Plan is no longer eligible for execution (environment changed or permissions missing).",
                status.HTTP_409_CONFLICT,
            )

        plan = self.plans.require_plan(payload.execution_plan_id)
        run = self.runs.create_pending_run(
            workflow_version_id=plan.workflow_version_id,
            execution_plan_id=plan.id,
            profile_id=payload.profile_id,
            idempotency_key=payload.idempotency_key,
        )
        for step in plan.steps:
            self.step_execs.create_attempt(
                workflow_run_id=run.id,
                execution_plan_step_id=step.id,
                attempt_number=1,
                idempotency_key=f"{run.id}:{step.step_key}:1",
                status=StepExecutionStatus.PENDING,
            )

        self.runs.transition_status(run.id, WorkflowRunStatus.RUNNING)
        self.audit.append(
            event_type=AuditEventType.RUN_STARTED,
            workflow_run_id=run.id,
            profile_id=payload.profile_id,
            message=f"Started controlled execution for plan revision {plan.plan_revision}.",
            structured_metadata={"execution_plan_id": plan.id, "plan_hash": plan.plan_hash},
            request_id=request_id,
        )
        self.session.flush()
        self._drive_execution(run, request_id=request_id)
        return self.get_run_detail(run_id=run.id, profile_id=payload.profile_id)

    def _drive_execution(self, run: WorkflowRun, *, request_id: str | None = None) -> None:
        plan = self.plans.require_plan(run.execution_plan_id)
        ver = self.versions.require_version(run.workflow_version_id)
        ctx = self._build_context(run, request_id=request_id)
        dispatcher = GuardedToolDispatcher(
            session=self.session,
            allow_destructive_execution=self.allow_destructive_execution,
            undo_root=self.undo_root,
        )

        attempts_by_step = {
            a.execution_plan_step_id: a for a in self.step_execs.list_by_run(run.id)
        }
        for step in plan.steps:
            if step.id not in attempts_by_step:
                attempts_by_step[step.id] = self.step_execs.create_attempt(
                    workflow_run_id=run.id,
                    execution_plan_step_id=step.id,
                    attempt_number=1,
                    idempotency_key=f"{run.id}:{step.step_key}:1",
                    status=StepExecutionStatus.PENDING,
                )
        status_by_key: dict[str, StepExecutionStatus] = {
            s.step_key: StepExecutionStatus(attempts_by_step[s.id].status)
            for s in plan.steps
        }

        all_aprs = list(
            self.session.scalars(select(HITLApproval).where(HITLApproval.workflow_run_id == run.id))
        )
        had_failure = False

        for step in plan.steps:
            attempt = attempts_by_step[step.id]
            cur_status = StepExecutionStatus(attempt.status)

            if cur_status == StepExecutionStatus.SUCCEEDED:
                continue
            if cur_status in {StepExecutionStatus.FAILED, StepExecutionStatus.BLOCKED, StepExecutionStatus.CANCELLED}:
                had_failure = True
                continue

            # Dependency check
            dep_failed = any(
                status_by_key.get(dep) in {
                    StepExecutionStatus.FAILED,
                    StepExecutionStatus.BLOCKED,
                    StepExecutionStatus.SKIPPED,
                    StepExecutionStatus.CANCELLED,
                }
                for dep in step.dependency_keys
            )
            if dep_failed:
                self.step_execs.transition_status(attempt.id, StepExecutionStatus.SKIPPED)
                attempt.error_code = "DEPENDENCY_FAILED"
                attempt.error_summary = "Skipped because a prerequisite step did not succeed."
                status_by_key[step.step_key] = StepExecutionStatus.SKIPPED
                had_failure = True
                continue

            # HITL check before execution
            spec = self.operation_policy.get_spec(step.action)
            action_fp = compute_action_fingerprint(
                action=step.action,
                parameters=step.parameters,
                resource_references=step.resource_references,
            )
            if spec and spec.requires_action_approval:
                matching_apr = next(
                    (
                        a
                        for a in all_aprs
                        if a.step_execution_id == attempt.id
                        and a.action_fingerprint == action_fp
                        and a.plan_hash == run.plan_hash
                    ),
                    None,
                )
                if matching_apr is None:
                    self.approvals.create_pending_approval(
                        workflow_run_id=run.id,
                        step_execution_id=attempt.id,
                        profile_id=run.profile_id,
                        approval_type=ApprovalType.DESTRUCTIVE_ACTION,
                        action_fingerprint=action_fp,
                        plan_hash=run.plan_hash,
                        request_summary=f"Approve step '{step.step_key}' ({step.action}).",
                        risk_level=spec.risk_level,
                    )
                    self.step_execs.transition_status(attempt.id, StepExecutionStatus.RUNNING)
                    self.step_execs.transition_status(attempt.id, StepExecutionStatus.AWAITING_APPROVAL)
                    self.runs.transition_status(run.id, WorkflowRunStatus.AWAITING_APPROVAL)
                    self.audit.append(
                        event_type=AuditEventType.APPROVAL_REQUESTED,
                        workflow_run_id=run.id,
                        profile_id=run.profile_id,
                        step_execution_id=attempt.id,
                        message=f"Paused for HITL approval on '{step.step_key}' ({step.action}).",
                        request_id=request_id,
                    )
                    return

                if matching_apr.status == HITLApprovalStatus.PENDING.value:
                    if run.status != WorkflowRunStatus.AWAITING_APPROVAL.value:
                        self.runs.transition_status(run.id, WorkflowRunStatus.AWAITING_APPROVAL)
                    return

                if matching_apr.status != HITLApprovalStatus.APPROVED.value:
                    self.step_execs.transition_status(attempt.id, StepExecutionStatus.BLOCKED)
                    attempt.error_code = PolicyReasonCode.APPROVAL_REJECTED.value
                    attempt.error_summary = f"Approval status is '{matching_apr.status}'."
                    status_by_key[step.step_key] = StepExecutionStatus.BLOCKED
                    had_failure = True
                    continue

            # Execute guarded step
            if cur_status in {StepExecutionStatus.PENDING, StepExecutionStatus.AWAITING_APPROVAL}:
                self.step_execs.transition_status(attempt.id, StepExecutionStatus.RUNNING)
            attempt.started_at = utc_now()
            t0 = time.perf_counter()

            active_grants = self.grants.list_by_profile_and_version(run.profile_id, ver.id)
            result = dispatcher.execute(
                context=ctx,
                proposed=ProposedAction(
                    action_identifier=step.action,
                    step_key=step.step_key,
                    parameters=step.parameters,
                    resource_references=step.resource_references,
                ),
                workflow_version=ver,
                execution_plan=plan,
                grants=active_grants,
                approvals=all_aprs,
            )
            attempt.completed_at = utc_now()
            attempt.duration_ms = int((time.perf_counter() - t0) * 1000)

            if result.status == "succeeded":
                self.step_execs.transition_status(attempt.id, StepExecutionStatus.SUCCEEDED)
                attempt.verification_status = VerificationStatus.VERIFIED.value
                attempt.result_metadata = result.outputs
                status_by_key[step.step_key] = StepExecutionStatus.SUCCEEDED
                self.audit.append(
                    event_type=AuditEventType.STEP_COMPLETED,
                    workflow_run_id=run.id,
                    profile_id=run.profile_id,
                    step_execution_id=attempt.id,
                    message=f"Step '{step.step_key}' ({step.action}) succeeded.",
                    request_id=request_id,
                )
            else:
                target_st = StepExecutionStatus.BLOCKED if result.status == "blocked" else StepExecutionStatus.FAILED
                self.step_execs.transition_status(attempt.id, target_st)
                attempt.verification_status = VerificationStatus.FAILED.value
                attempt.error_code = result.reason_code
                attempt.error_summary = result.error
                status_by_key[step.step_key] = target_st
                had_failure = True
                self.audit.append(
                    event_type=AuditEventType.STEP_FAILED,
                    severity=AuditSeverity.WARNING,
                    workflow_run_id=run.id,
                    profile_id=run.profile_id,
                    step_execution_id=attempt.id,
                    message=f"Step '{step.step_key}' {result.status}: {result.error}",
                    request_id=request_id,
                )

        if had_failure:
            any_ok = any(st == StepExecutionStatus.SUCCEEDED for st in status_by_key.values())
            final_st = WorkflowRunStatus.COMPLETED_WITH_ERRORS if any_ok else WorkflowRunStatus.FAILED
            self.runs.transition_status(
                run.id,
                final_st,
                failure_code="STEP_EXECUTION_ERROR",
                failure_summary="One or more workflow steps failed or were blocked.",
            )
            from backend.services.reporting_service import VerificationAndReportingService

            VerificationAndReportingService(self.session).verify_run_internal(
                run,
                request_id=request_id,
            )
        else:
            from backend.services.reporting_service import VerificationAndReportingService

            ver = VerificationAndReportingService(self.session).verify_run_internal(
                run,
                request_id=request_id,
            )
            if ver.overall_verified:
                self.runs.transition_status(run.id, WorkflowRunStatus.COMPLETED)

    def decide_approval(
        self,
        *,
        run_id: str,
        approval_id: str,
        payload: RunApprovalDecisionRequest,
        request_id: str | None = None,
    ) -> WorkflowRunDetailResponse:
        run = self._get_run_and_verify_profile(run_id, payload.profile_id)
        try:
            apr = self.domain_service.record_approval_decision_with_audit(
                approval_id=approval_id,
                profile_id=payload.profile_id,
                decision=HITLApprovalStatus(payload.decision),
                decision_reason=payload.decision_reason,
                request_id=request_id,
            )
        except (ApprovalConflictError, CrossProfileMismatchError) as exc:
            raise RingCraftAPIError("APPROVAL_CONFLICT", str(exc), status.HTTP_409_CONFLICT) from exc

        if apr.workflow_run_id != run.id:
            raise RingCraftAPIError("NOT_FOUND", "Approval does not belong to this run.", status.HTTP_404_NOT_FOUND)

        if payload.decision == "APPROVED" and run.status == WorkflowRunStatus.AWAITING_APPROVAL.value:
            self.runs.transition_status(run.id, WorkflowRunStatus.RUNNING)
            self._drive_execution(run, request_id=request_id)
        elif payload.decision == "REJECTED":
            if apr.step_execution_id:
                self.step_execs.transition_status(apr.step_execution_id, StepExecutionStatus.BLOCKED)
            if run.status in {WorkflowRunStatus.AWAITING_APPROVAL.value, WorkflowRunStatus.RUNNING.value}:
                self.runs.transition_status(
                    run.id,
                    WorkflowRunStatus.FAILED,
                    failure_code="APPROVAL_REJECTED",
                    failure_summary=payload.decision_reason or "Rejected by user.",
                )

        return self.get_run_detail(run_id=run.id, profile_id=payload.profile_id)

    def cancel_run(
        self,
        *,
        run_id: str,
        payload: RunCancelRequest,
        request_id: str | None = None,
    ) -> WorkflowRunDetailResponse:
        run = self._get_run_and_verify_profile(run_id, payload.profile_id)
        if run.status in {
            WorkflowRunStatus.PENDING.value,
            WorkflowRunStatus.RUNNING.value,
            WorkflowRunStatus.AWAITING_APPROVAL.value,
        }:
            self.runs.transition_status(run.id, WorkflowRunStatus.CANCELLATION_REQUESTED)
            self.runs.transition_status(
                run.id,
                WorkflowRunStatus.CANCELLED,
                failure_code="CANCELLED",
                failure_summary=payload.reason,
            )
            for attempt in self.step_execs.list_by_run(run.id):
                if attempt.status in {StepExecutionStatus.PENDING.value, StepExecutionStatus.AWAITING_APPROVAL.value}:
                    self.step_execs.transition_status(attempt.id, StepExecutionStatus.CANCELLED)
            for apr in self.approvals.list_pending(run.id):
                self.approvals.record_decision(
                    approval_id=apr.id,
                    profile_id=payload.profile_id,
                    decision=HITLApprovalStatus.CANCELLED,
                    decision_reason=payload.reason,
                )
        return self.get_run_detail(run_id=run.id, profile_id=payload.profile_id)

    def recover_interrupted_run(
        self,
        *,
        run_id: str,
        profile_id: str,
        request_id: str | None = None,
    ) -> WorkflowRunDetailResponse:
        """Reconcile interrupted RUNNING steps with TransactionJournalEntry and resume."""
        run = self._get_run_and_verify_profile(run_id, profile_id)
        if run.status != WorkflowRunStatus.RUNNING.value:
            return self.get_run_detail(run_id=run.id, profile_id=profile_id)

        plan = self.plans.require_plan(run.execution_plan_id)
        step_by_id = {s.id: s for s in plan.steps}
        entries = self.journals.list_by_run(run.id)

        for attempt in self.step_execs.list_by_run(run.id):
            if attempt.status == StepExecutionStatus.RUNNING.value:
                step = step_by_id[attempt.execution_plan_step_id]
                fp = compute_action_fingerprint(
                    action=step.action,
                    parameters=step.parameters,
                    resource_references=step.resource_references,
                )
                matched = next((e for e in entries if e.operation_fingerprint == fp), None)
                if matched and matched.status == TransactionJournalStatus.APPLIED.value:
                    self.step_execs.transition_status(attempt.id, StepExecutionStatus.SUCCEEDED)
                    attempt.verification_status = VerificationStatus.VERIFIED.value
                else:
                    self.step_execs.transition_status(attempt.id, StepExecutionStatus.FAILED)
                    attempt.error_code = "INTERRUPTED_MUTATION"
                    attempt.error_summary = "Step was interrupted before completion; not retried blindly."

        self._drive_execution(run, request_id=request_id)
        return self.get_run_detail(run_id=run.id, profile_id=profile_id)

    def rollback_run(
        self,
        *,
        run_id: str,
        payload: RunRollbackRequest,
        request_id: str | None = None,
    ) -> RollbackResult:
        run = self._get_run_and_verify_profile(run_id, payload.profile_id)
        ctx = self._build_context(run, request_id=request_id)
        return RollbackService(self.session, self.path_guard).rollback_run(
            context=ctx,
            undo_root=self.undo_root,
        )
