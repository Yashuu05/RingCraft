"""Phase 12 Post-Execution Verification, Audit Querying, Artifact Persistence & Bilingual Reporting."""

from __future__ import annotations

import hashlib
import os
import zipfile
from pathlib import Path
from typing import Any, Callable

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.exceptions import RingCraftAPIError
from backend.domain.enums import (
    ArtifactType,
    AuditEventType,
    AuditSeverity,
    HITLApprovalStatus,
    PermissionGrantStatus,
    StepExecutionStatus,
    TransactionJournalStatus,
    VerificationStatus,
    WorkflowRunStatus,
)
from backend.models.execution_artifact import ExecutionArtifact
from backend.models.hitl_approval import HITLApproval
from backend.models.workflow_run import WorkflowRun
from backend.repositories import (
    AuditLogRepository,
    EnvironmentBindingRepository,
    ExecutionArtifactRepository,
    ExecutionPlanRepository,
    PermissionGrantRepository,
    StepExecutionRepository,
    TransactionJournalRepository,
    WorkflowRepository,
    WorkflowRunRepository,
    WorkflowVersionRepository,
)
from backend.schemas.reporting import (
    AuditLogRead,
    ExecutionArtifactRead,
    ExecutionReportResponse,
    ReportApprovalRecord,
    ReportOutcome,
    ReportPermissionRecord,
    ReportTaskSummary,
    RunVerificationResponse,
    StepVerificationEvidence,
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _infer_artifact_type(action: str, path: Path) -> tuple[ArtifactType, str]:
    suffix = path.suffix.lower()
    if action == "zip_folder" or suffix == ".zip":
        return ArtifactType.SUBMISSION_ZIP, "application/zip"
    if suffix in (".md", ".markdown"):
        return ArtifactType.REPORT_MARKDOWN, "text/markdown"
    if suffix in (".txt", ".json", ".csv", ".pdf", ".docx"):
        return ArtifactType.DOCUMENT, "text/plain" if suffix == ".txt" else "application/octet-stream"
    return ArtifactType.OTHER, "application/octet-stream"


class VerificationAndReportingService:
    """Deterministic post-execution verifier and bilingual (en/hi) audit report generator."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.runs = WorkflowRunRepository(session)
        self.plans = ExecutionPlanRepository(session)
        self.versions = WorkflowVersionRepository(session)
        self.workflows = WorkflowRepository(session)
        self.bindings = EnvironmentBindingRepository(session)
        self.grants = PermissionGrantRepository(session)
        self.step_execs = StepExecutionRepository(session)
        self.artifacts = ExecutionArtifactRepository(session)
        self.audit = AuditLogRepository(session)
        self.journals = TransactionJournalRepository(session)

    def _require_run_for_profile(self, run_id: str, profile_id: str) -> WorkflowRun:
        run = self.runs.get_run(run_id)
        if run is None or run.profile_id != profile_id:
            raise RingCraftAPIError(
                code="RUN_NOT_FOUND",
                message="Workflow run not found for this profile.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return run

    def _binding_roots(self, profile_id: str) -> list[tuple[str, Path]]:
        rows = self.bindings.list_by_profile(profile_id)
        out: list[tuple[str, Path]] = []
        for b in rows:
            try:
                out.append((b.binding_key, Path(b.local_reference).resolve()))
            except OSError:
                continue
        return out

    def _sanitise_path(self, raw_path: str, roots: list[tuple[str, Path]]) -> str:
        if not raw_path:
            return ""
        try:
            resolved = Path(raw_path).resolve()
        except OSError:
            return os.path.basename(raw_path)
        for key, root in roots:
            try:
                rel = resolved.relative_to(root)
                rel_posix = rel.as_posix()
                return f"{{{key}}}/{rel_posix}" if rel_posix != "." else f"{{{key}}}"
            except ValueError:
                continue
        return resolved.name or os.path.basename(raw_path)

    def _sanitise_text(self, text: str, roots: list[tuple[str, Path]]) -> str:
        sanitised = text
        for key, root in roots:
            root_str = str(root)
            if root_str in sanitised:
                sanitised = sanitised.replace(root_str, f"{{{key}}}")
            root_posix = root.as_posix()
            if root_posix in sanitised:
                sanitised = sanitised.replace(root_posix, f"{{{key}}}")
        return sanitised

    def _expected_outputs_for_step(self, action: str, params: dict[str, Any]) -> list[tuple[str, str]]:
        """Return list of (kind, raw_path) expected to exist after a SUCCEEDED step."""
        if action == "create_file":
            p = str(params.get("path", "")).strip()
            return [("file", p)] if p else []
        if action in ("copy_file", "rename_file", "move_file"):
            p = str(params.get("dest_path") or params.get("new_path") or "").strip()
            return [("file", p)] if p else []
        if action == "zip_folder":
            p = str(params.get("output_zip_path", "")).strip()
            return [("zip", p)] if p else []
        if action == "create_single_folder":
            p = str(params.get("path", "")).strip()
            return [("dir", p)] if p else []
        if action == "create_multiple_folders":
            paths = params.get("paths") or []
            return [("dir", str(p).strip()) for p in paths if str(p).strip()]
        return []

    def _classify_outcome(
        self,
        run: WorkflowRun,
        attempts: list[Any],
        approvals: list[HITLApproval],
        missing_outputs: list[str],
        invalid_archives: list[str],
    ) -> ReportOutcome:
        st = WorkflowRunStatus(run.status)
        if st == WorkflowRunStatus.ROLLED_BACK:
            return "ROLLED_BACK"
        if st == WorkflowRunStatus.CANCELLED:
            return "CANCELLED"
        if st == WorkflowRunStatus.AWAITING_APPROVAL:
            return "BLOCKED"
        has_blocked = any(a.status == StepExecutionStatus.BLOCKED.value for a in attempts)
        has_rejected = any(a.status == HITLApprovalStatus.REJECTED.value for a in approvals)
        if st == WorkflowRunStatus.FAILED:
            if has_blocked or has_rejected or run.failure_code in ("POLICY_BLOCKED", "APPROVAL_REJECTED"):
                return "BLOCKED"
            return "FAILED"
        if missing_outputs or invalid_archives or st == WorkflowRunStatus.COMPLETED_WITH_ERRORS:
            any_verified = any(
                a.status == StepExecutionStatus.SUCCEEDED.value
                and a.verification_status == VerificationStatus.VERIFIED.value
                for a in attempts
            )
            return "PARTIALLY_SUCCEEDED" if any_verified else "FAILED"
        if st == WorkflowRunStatus.COMPLETED:
            return "SUCCEEDED"
        return "PARTIALLY_SUCCEEDED"

    def verify_run_internal(
        self,
        run: WorkflowRun,
        *,
        request_id: str | None = None,
    ) -> RunVerificationResponse:
        """Deterministically verify step outputs, checksums, and archives; persist ExecutionArtifacts."""
        plan = self.plans.require_plan(run.execution_plan_id)
        step_by_id = {s.id: s for s in plan.steps}
        attempts = self.step_execs.list_by_run(run.id)
        roots = self._binding_roots(run.profile_id)
        existing_artifacts = {
            (a.step_execution_id, a.storage_reference): a
            for a in self.artifacts.list_by_run(run.id)
        }

        all_missing: list[str] = []
        all_invalid_archives: list[str] = []
        evidence: list[StepVerificationEvidence] = []

        is_rolled_back = run.status == WorkflowRunStatus.ROLLED_BACK.value

        for attempt in attempts:
            step = step_by_id.get(attempt.execution_plan_step_id)
            if step is None:
                continue
            step_st = StepExecutionStatus(attempt.status)
            checked_paths: list[str] = []
            missing: list[str] = []
            invalid_zips: list[str] = []
            checksums: dict[str, str] = {}
            notes: list[str] = []

            if step_st == StepExecutionStatus.SUCCEEDED and not is_rolled_back:
                expected = self._expected_outputs_for_step(step.action, step.parameters)
                step_ok = True
                for kind, raw_p in expected:
                    safe_p = self._sanitise_path(raw_p, roots)
                    checked_paths.append(safe_p)
                    path_obj = Path(raw_p)
                    if not path_obj.exists():
                        missing.append(safe_p)
                        all_missing.append(safe_p)
                        step_ok = False
                        notes.append(f"Expected output missing: {safe_p}")
                        continue

                    if kind == "dir":
                        if not path_obj.is_dir():
                            missing.append(safe_p)
                            all_missing.append(safe_p)
                            step_ok = False
                            notes.append(f"Expected directory is not a directory: {safe_p}")
                        continue

                    if not path_obj.is_file():
                        missing.append(safe_p)
                        all_missing.append(safe_p)
                        step_ok = False
                        notes.append(f"Expected file is not a regular file: {safe_p}")
                        continue

                    digest = _sha256_file(path_obj)
                    size_bytes = path_obj.stat().st_size
                    checksums[safe_p] = digest
                    recorded_checksum = (attempt.result_metadata or {}).get("checksum")
                    if recorded_checksum and recorded_checksum != digest:
                        step_ok = False
                        notes.append(f"Checksum mismatch for {safe_p}")

                    art_status = VerificationStatus.VERIFIED
                    if kind == "zip":
                        try:
                            with zipfile.ZipFile(path_obj, "r") as zf:
                                bad = zf.testzip()
                                names = zf.namelist()
                                if bad is not None or len(names) == 0:
                                    invalid_zips.append(safe_p)
                                    all_invalid_archives.append(safe_p)
                                    step_ok = False
                                    art_status = VerificationStatus.FAILED
                                    notes.append(f"Archive invalid or empty: {safe_p}")
                        except (zipfile.BadZipFile, OSError):
                            invalid_zips.append(safe_p)
                            all_invalid_archives.append(safe_p)
                            step_ok = False
                            art_status = VerificationStatus.FAILED
                            notes.append(f"Corrupted ZIP archive: {safe_p}")

                    art_type, ctype = _infer_artifact_type(step.action, path_obj)
                    if (attempt.id, safe_p) not in existing_artifacts:
                        art = self.artifacts.record_metadata(
                            workflow_run_id=run.id,
                            step_execution_id=attempt.id,
                            artifact_type=art_type,
                            display_name=path_obj.name,
                            storage_reference=safe_p,
                            content_type=ctype,
                            size_bytes=size_bytes,
                            checksum=digest,
                            verification_status=art_status,
                        )
                        existing_artifacts[(attempt.id, safe_p)] = art
                    else:
                        art = existing_artifacts[(attempt.id, safe_p)]
                        art.size_bytes = size_bytes
                        art.checksum = digest
                        art.verification_status = art_status.value

                # Also verify verify_archive tool result if present
                if step.action == "verify_archive":
                    meta_valid = (attempt.result_metadata or {}).get("valid")
                    if meta_valid is False:
                        step_ok = False
                        notes.append("Archive verification tool reported invalid archive.")

                attempt.verification_status = (
                    VerificationStatus.VERIFIED.value if step_ok else VerificationStatus.FAILED.value
                )
                if not step_ok and not attempt.error_code:
                    attempt.error_code = "POSTCONDITION_FAILED"
                    attempt.error_summary = "; ".join(notes)
            elif is_rolled_back:
                attempt.verification_status = VerificationStatus.NOT_APPLICABLE.value

            evidence.append(
                StepVerificationEvidence(
                    step_key=step.step_key,
                    action=step.action,
                    step_status=step_st,
                    verification_status=VerificationStatus(attempt.verification_status),
                    checked_paths=checked_paths,
                    missing_outputs=missing,
                    invalid_archives=invalid_zips,
                    checksums=checksums,
                    postconditions_checked=list(step.expected_postconditions or []),
                    notes="; ".join(notes) if notes else "Verified",
                )
            )

        # Never report COMPLETED when required outputs are missing or archives are invalid
        if (all_missing or all_invalid_archives) and run.status == WorkflowRunStatus.RUNNING.value:
            any_verified = any(
                a.status == StepExecutionStatus.SUCCEEDED.value
                and a.verification_status == VerificationStatus.VERIFIED.value
                for a in attempts
            )
            target_run_st = (
                WorkflowRunStatus.COMPLETED_WITH_ERRORS if any_verified else WorkflowRunStatus.FAILED
            )
            self.runs.transition_status(
                run.id,
                target_run_st,
                failure_code="POST_EXECUTION_VERIFICATION_FAILED",
                failure_summary="Required outputs missing or archive verification failed.",
            )

        approvals = list(
            self.session.scalars(select(HITLApproval).where(HITLApproval.workflow_run_id == run.id))
        )
        all_steps_verified = bool(evidence) and all(
            e.step_status == StepExecutionStatus.SUCCEEDED
            and e.verification_status in (VerificationStatus.VERIFIED, VerificationStatus.NOT_APPLICABLE)
            for e in evidence
        )
        overall_verified = all_steps_verified and not all_missing and not all_invalid_archives
        if run.status == WorkflowRunStatus.RUNNING.value and overall_verified:
            outcome: ReportOutcome = "SUCCEEDED"
        else:
            outcome = self._classify_outcome(run, attempts, approvals, all_missing, all_invalid_archives)

        self.audit.append(
            event_type=AuditEventType.VERIFICATION_COMPLETED,
            severity=AuditSeverity.INFO if overall_verified else AuditSeverity.WARNING,
            workflow_run_id=run.id,
            profile_id=run.profile_id,
            message=f"Post-execution verification completed with outcome '{outcome}'.",
            structured_metadata={
                "outcome": outcome,
                "missing_outputs": all_missing,
                "invalid_archives": all_invalid_archives,
            },
            request_id=request_id,
        )

        return RunVerificationResponse(
            run_id=run.id,
            run_status=WorkflowRunStatus(run.status),
            outcome=outcome,
            overall_verified=overall_verified,
            missing_outputs=all_missing,
            invalid_archives=all_invalid_archives,
            step_evidence=evidence,
            artifacts=self._serialize_artifacts(self.artifacts.list_by_run(run.id), roots),
        )

    def _serialize_artifacts(
        self,
        rows: list[ExecutionArtifact],
        roots: list[tuple[str, Path]],
    ) -> list[ExecutionArtifactRead]:
        return [
            ExecutionArtifactRead(
                id=a.id,
                workflow_run_id=a.workflow_run_id,
                step_execution_id=a.step_execution_id,
                artifact_type=ArtifactType(a.artifact_type),
                display_name=a.display_name,
                resource_reference=self._sanitise_path(a.storage_reference, roots)
                if not a.storage_reference.startswith("{")
                else a.storage_reference,
                content_type=a.content_type,
                size_bytes=a.size_bytes,
                checksum=a.checksum,
                verification_status=VerificationStatus(a.verification_status),
                created_at=a.created_at,
            )
            for a in rows
        ]

    def verify_run(
        self,
        *,
        run_id: str,
        profile_id: str,
        request_id: str | None = None,
    ) -> RunVerificationResponse:
        run = self._require_run_for_profile(run_id, profile_id)
        return self.verify_run_internal(run, request_id=request_id)

    def list_artifacts(self, *, run_id: str, profile_id: str) -> list[ExecutionArtifactRead]:
        self._require_run_for_profile(run_id, profile_id)
        roots = self._binding_roots(profile_id)
        rows = self.artifacts.list_by_run(run_id)
        return self._serialize_artifacts(rows, roots)

    def list_audit_logs(
        self,
        *,
        run_id: str,
        profile_id: str,
        limit: int = 200,
        offset: int = 0,
    ) -> list[AuditLogRead]:
        self._require_run_for_profile(run_id, profile_id)
        roots = self._binding_roots(profile_id)
        rows = self.audit.list_by_run(run_id, limit=limit, offset=offset)
        return [
            AuditLogRead(
                id=r.id,
                workflow_run_id=r.workflow_run_id,
                step_execution_id=r.step_execution_id,
                event_type=r.event_type,
                severity=AuditSeverity(r.severity),
                sequence_number=r.sequence_number,
                message=self._sanitise_text(r.message, roots),
                structured_metadata=r.structured_metadata or {},
                request_id=r.request_id,
                created_at=r.created_at,
            )
            for r in rows
        ]

    def _build_bilingual_summaries(
        self,
        *,
        objective: str,
        outcome: ReportOutcome,
        completed_count: int,
        failed_count: int,
        blocked_count: int,
        artifact_names: list[str],
        missing_outputs: list[str],
        invalid_archives: list[str],
        rollback_available: bool,
    ) -> tuple[str, str]:
        art_text_en = ", ".join(artifact_names) if artifact_names else "none"
        art_text_hi = ", ".join(artifact_names) if artifact_names else "कोई नहीं"

        outcome_hi_map = {
            "SUCCEEDED": "सफल",
            "PARTIALLY_SUCCEEDED": "आंशिक रूप से सफल",
            "FAILED": "विफल",
            "BLOCKED": "अवरुद्ध",
            "CANCELLED": "रद्द",
            "ROLLED_BACK": "वापस लिया गया (रोलबैक)",
        }
        outcome_hi = outcome_hi_map[outcome]

        en_parts = [
            f"Objective: {objective}.",
            f"Outcome: {outcome} ({completed_count} completed, {failed_count} failed, {blocked_count} blocked).",
            f"Artifacts: {art_text_en}.",
        ]
        if missing_outputs:
            en_parts.append(f"Missing outputs: {', '.join(missing_outputs)}.")
        if invalid_archives:
            en_parts.append(f"Invalid archives: {', '.join(invalid_archives)}.")
        en_parts.append(f"Rollback available: {'Yes' if rollback_available else 'No'}.")

        hi_parts = [
            f"उद्देश्य: {objective}।",
            f"परिणाम: {outcome_hi} ({completed_count} पूर्ण, {failed_count} विफल, {blocked_count} अवरुद्ध)।",
            f"निर्मित फाइलें: {art_text_hi}।",
        ]
        if missing_outputs:
            hi_parts.append(f"अनुपस्थित आउटपुट: {', '.join(missing_outputs)}।")
        if invalid_archives:
            hi_parts.append(f"अमान्य आर्काइव: {', '.join(invalid_archives)}।")
        hi_parts.append(f"रोलबैक उपलब्ध: {'हाँ' if rollback_available else 'नहीं'}।")

        return " ".join(en_parts), " ".join(hi_parts)

    def generate_report(
        self,
        *,
        run_id: str,
        profile_id: str,
        run_verification: bool = True,
        llm_summarizer: Callable[[dict[str, Any]], tuple[str, str]] | None = None,
    ) -> ExecutionReportResponse:
        run = self._require_run_for_profile(run_id, profile_id)
        ver_res = (
            self.verify_run_internal(run)
            if run_verification and run.status != WorkflowRunStatus.ROLLED_BACK.value
            else None
        )

        plan = self.plans.require_plan(run.execution_plan_id)
        version = self.versions.get_version(run.workflow_version_id)
        objective = version.goal_template if version else "Workflow execution"
        step_by_id = {s.id: s for s in plan.steps}
        attempts = self.step_execs.list_by_run(run.id)

        completed_tasks: list[ReportTaskSummary] = []
        failed_tasks: list[ReportTaskSummary] = []
        blocked_tasks: list[ReportTaskSummary] = []
        pending_tasks: list[ReportTaskSummary] = []
        total_step_ms = 0

        for a in attempts:
            step = step_by_id.get(a.execution_plan_step_id)
            if step is None:
                continue
            total_step_ms += a.duration_ms or 0
            item = ReportTaskSummary(
                step_key=step.step_key,
                action=step.action,
                status=StepExecutionStatus(a.status),
                verification_status=VerificationStatus(a.verification_status),
                duration_ms=a.duration_ms,
                error_code=a.error_code,
                error_summary=a.error_summary,
            )
            if a.status == StepExecutionStatus.SUCCEEDED.value:
                completed_tasks.append(item)
            elif a.status == StepExecutionStatus.FAILED.value:
                failed_tasks.append(item)
            elif a.status in (StepExecutionStatus.BLOCKED.value, StepExecutionStatus.AWAITING_APPROVAL.value):
                blocked_tasks.append(item)
            else:
                pending_tasks.append(item)

        grants = self.grants.list_by_profile_and_version(profile_id, run.workflow_version_id)
        perm_records = [
            ReportPermissionRecord(
                resource_reference=g.resource_reference,
                operation=g.operation,
                scope=g.scope,
                status=PermissionGrantStatus(g.status),
            )
            for g in grants
        ]
        aprs = list(
            self.session.scalars(select(HITLApproval).where(HITLApproval.workflow_run_id == run.id))
        )
        apr_records = [
            ReportApprovalRecord(
                id=ap.id,
                action_type=ap.approval_type,
                status=HITLApprovalStatus(ap.status),
                decision_reason=ap.decision_reason or "",
            )
            for ap in aprs
        ]

        missing_outputs = ver_res.missing_outputs if ver_res else []
        invalid_archives = ver_res.invalid_archives if ver_res else []
        step_evidence = ver_res.step_evidence if ver_res else []
        artifacts = ver_res.artifacts if ver_res else self.list_artifacts(run_id=run.id, profile_id=profile_id)
        outcome = self._classify_outcome(run, attempts, aprs, missing_outputs, invalid_archives)

        if run.started_at and run.completed_at:
            duration_ms = max(0, int((run.completed_at - run.started_at).total_seconds() * 1000))
        else:
            duration_ms = total_step_ms

        reversible = [
            j
            for j in self.journals.list_reversible_desc(run.id)
            if j.status == TransactionJournalStatus.APPLIED.value
        ]
        rollback_available = bool(reversible) and run.status != WorkflowRunStatus.ROLLED_BACK.value

        summary_en, summary_hi = self._build_bilingual_summaries(
            objective=objective,
            outcome=outcome,
            completed_count=len(completed_tasks),
            failed_count=len(failed_tasks),
            blocked_count=len(blocked_tasks),
            artifact_names=[a.display_name for a in artifacts],
            missing_outputs=missing_outputs,
            invalid_archives=invalid_archives,
            rollback_available=rollback_available,
        )
        if llm_summarizer is not None:
            try:
                cand_en, cand_hi = llm_summarizer(
                    {
                        "objective": objective,
                        "outcome": outcome,
                        "completed_count": len(completed_tasks),
                        "failed_count": len(failed_tasks),
                        "blocked_count": len(blocked_tasks),
                        "missing_outputs": missing_outputs,
                        "invalid_archives": invalid_archives,
                    }
                )
                # Guard against fabricated success in optional LLM summary
                if cand_en and cand_hi and not (outcome != "SUCCEEDED" and "succeeded" in cand_en.lower()):
                    summary_en, summary_hi = cand_en, cand_hi
            except Exception:
                pass

        return ExecutionReportResponse(
            run_id=run.id,
            workflow_version_id=run.workflow_version_id,
            execution_plan_id=run.execution_plan_id,
            profile_id=run.profile_id,
            objective=objective,
            outcome=outcome,
            run_status=WorkflowRunStatus(run.status),
            completed_tasks=completed_tasks,
            failed_tasks=failed_tasks,
            blocked_tasks=blocked_tasks,
            pending_tasks=pending_tasks,
            artifacts=artifacts,
            permissions=perm_records,
            approvals=apr_records,
            verification_evidence=step_evidence,
            missing_outputs=missing_outputs,
            invalid_archives=invalid_archives,
            execution_duration_ms=duration_ms,
            rollback_available=rollback_available,
            summary_en=summary_en,
            summary_hi=summary_hi,
        )
