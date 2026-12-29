"""Repository for HITLApproval with compare-and-set concurrency protection."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.domain.enums import ApprovalType, HITLApprovalStatus, RiskLevel
from backend.domain.exceptions import (
    ApprovalConflictError,
    CrossProfileMismatchError,
    EntityNotFoundError,
)
from backend.domain.identifiers import ensure_utc, new_uuid, utc_now
from backend.domain.transitions import HITL_APPROVAL_TRANSITIONS, validate_transition
from backend.models.hitl_approval import HITLApproval
from backend.models.workflow_run import WorkflowRun


class HITLApprovalRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create_pending_approval(
        self,
        *,
        workflow_run_id: str,
        profile_id: str,
        approval_type: ApprovalType,
        action_fingerprint: str,
        plan_hash: str,
        request_summary: str,
        risk_level: RiskLevel = RiskLevel.HIGH,
        step_execution_id: str | None = None,
        expires_at: datetime | None = None,
    ) -> HITLApproval:
        run = self.session.get(WorkflowRun, workflow_run_id)
        if run is None:
            raise EntityNotFoundError(f"WorkflowRun '{workflow_run_id}' not found.")
        if run.profile_id != profile_id:
            raise CrossProfileMismatchError("HITLApproval profile_id must match WorkflowRun profile_id.")
        if run.plan_hash != plan_hash:
            raise CrossProfileMismatchError("HITLApproval plan_hash must match WorkflowRun plan_hash.")

        approval = HITLApproval(
            id=new_uuid(),
            workflow_run_id=workflow_run_id,
            step_execution_id=step_execution_id,
            profile_id=profile_id,
            approval_type=approval_type.value,
            action_fingerprint=action_fingerprint,
            plan_hash=plan_hash,
            request_summary=request_summary,
            risk_level=risk_level.value,
            status=HITLApprovalStatus.PENDING.value,
            expires_at=expires_at,
        )
        self.session.add(approval)
        self.session.flush()
        return approval

    def get_approval(self, approval_id: str) -> HITLApproval | None:
        return self.session.get(HITLApproval, approval_id)

    def list_pending(self, workflow_run_id: str) -> list[HITLApproval]:
        stmt = (
            select(HITLApproval)
            .where(
                HITLApproval.workflow_run_id == workflow_run_id,
                HITLApproval.status == HITLApprovalStatus.PENDING.value,
            )
            .order_by(HITLApproval.requested_at.asc())
        )
        return list(self.session.scalars(stmt))

    def record_decision(
        self,
        *,
        approval_id: str,
        profile_id: str,
        decision: HITLApprovalStatus,
        decision_reason: str = "",
    ) -> HITLApproval:
        approval = self.get_approval(approval_id)
        if approval is None:
            raise EntityNotFoundError(f"HITLApproval '{approval_id}' not found.")
        if approval.profile_id != profile_id:
            raise CrossProfileMismatchError("Approval decision profile_id mismatch.")

        current = HITLApprovalStatus(approval.status)
        if current == decision:
            return approval  # Idempotent repeat of identical decision

        if current != HITLApprovalStatus.PENDING:
            raise ApprovalConflictError(
                f"Cannot change terminal HITLApproval status from '{current.value}' to '{decision.value}'."
            )

        now = utc_now()
        exp = ensure_utc(approval.expires_at)
        if exp is not None and now > exp:
            approval.status = HITLApprovalStatus.EXPIRED.value
            self.session.flush()
            raise ApprovalConflictError("HITLApproval has expired and cannot be approved or rejected.")

        validate_transition("HITLApproval", current, decision, HITL_APPROVAL_TRANSITIONS)

        stmt = (
            update(HITLApproval)
            .where(
                HITLApproval.id == approval_id,
                HITLApproval.status == HITLApprovalStatus.PENDING.value,
            )
            .values(
                status=decision.value,
                decided_at=now,
                decision_reason=decision_reason,
            )
        )
        result = self.session.execute(stmt)
        if result.rowcount != 1:
            raise ApprovalConflictError("Concurrent modification prevented decision update.")

        self.session.refresh(approval)
        return approval
