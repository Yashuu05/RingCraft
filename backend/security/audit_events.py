"""Sanitised security audit event helper (no raw secrets or unnecessary absolute paths)."""

from __future__ import annotations

import logging
from sqlalchemy.orm import Session

from backend.domain.enums import AuditEventType, AuditSeverity
from backend.repositories.audit import AuditLogRepository
from backend.security.contracts import PolicyDecision, PolicyDecisionType, PolicyReasonCode

logger = logging.getLogger("ringcraft.security.audit")


def _map_event_type(decision: PolicyDecision) -> AuditEventType:
    if decision.reason_code in {
        PolicyReasonCode.PATH_OUTSIDE_ALLOWED_SCOPE,
        PolicyReasonCode.PATH_TRAVERSAL_DETECTED,
        PolicyReasonCode.UNC_PATH_BLOCKED,
        PolicyReasonCode.DEVICE_PATH_BLOCKED,
        PolicyReasonCode.SYMLINK_BLOCKED,
        PolicyReasonCode.REPARSE_POINT_BLOCKED,
        PolicyReasonCode.SENSITIVE_RESOURCE_BLOCKED,
        PolicyReasonCode.CLOUD_EXECUTION_BLOCKED,
    }:
        return AuditEventType.POLICY_BLOCKED
    if decision.decision == PolicyDecisionType.REQUIRE_APPROVAL:
        return AuditEventType.APPROVAL_REQUESTED
    return AuditEventType.VERIFICATION_COMPLETED


def record_policy_decision_audit(
    decision: PolicyDecision,
    *,
    session: Session | None = None,
    request_id: str | None = None,
) -> None:
    """Record a sanitised security decision to AuditLog (if run exists) or structured security log."""
    severity = (
        AuditSeverity.INFO
        if decision.decision == PolicyDecisionType.ALLOW
        else AuditSeverity.WARNING
    )
    logger.info(
        "policy_decision id=%s decision=%s reason=%s action=%s risk=%s profile=%s",
        decision.decision_id,
        decision.decision.value,
        decision.reason_code.value,
        decision.action_identifier,
        decision.risk_level.value,
        decision.profile_id,
    )
    if session is not None and decision.workflow_run_id is not None:
        AuditLogRepository(session).append(
            event_type=_map_event_type(decision),
            severity=severity,
            workflow_run_id=decision.workflow_run_id,
            profile_id=decision.profile_id,
            message=decision.message,
            structured_metadata={
                "decision_id": decision.decision_id,
                "decision": decision.decision.value,
                "reason_code": decision.reason_code.value,
                "action_identifier": decision.action_identifier,
                "risk_level": decision.risk_level.value,
                "policy_version": decision.policy_version,
            },
            request_id=request_id,
        )
