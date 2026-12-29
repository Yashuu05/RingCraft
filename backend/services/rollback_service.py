"""Reverse-order transactional rollback service with conflict detection and policy checks."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.domain.enums import (
    AuditEventType,
    AuditSeverity,
    RollbackSnapshotStatus,
    SnapshotType,
    TransactionJournalStatus,
    WorkflowRunStatus,
)
from backend.domain.exceptions import CrossProfileMismatchError, EntityNotFoundError
from backend.repositories.audit import AuditLogRepository
from backend.repositories.recovery import (
    RollbackSnapshotRepository,
    TransactionJournalRepository,
)
from backend.repositories.runs import WorkflowRunRepository
from backend.security.contracts import PolicyDecisionType
from backend.security.path_policy import PathPolicyGuard
from backend.security.security_context import SecurityContext


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


class RollbackItemResult(BaseModel):
    journal_entry_id: str
    operation_type: str
    outcome: Literal["reverted", "skipped_already_reverted", "conflict", "failed"]
    detail: str


class RollbackResult(BaseModel):
    workflow_run_id: str
    status: Literal["rolled_back", "already_rolled_back", "rollback_failed", "denied"]
    reverted_count: int = 0
    conflict_count: int = 0
    items: list[RollbackItemResult] = Field(default_factory=list)
    error: str | None = None


class RollbackService:
    """
    Executes reverse-order rollback using persisted TransactionJournalEntry and
    RollbackSnapshot records, enforcing PathPolicyGuard and profile ownership.
    """

    def __init__(self, session: Session, path_guard: PathPolicyGuard | None = None) -> None:
        self.session = session
        self.path_guard = path_guard or PathPolicyGuard()
        self.runs = WorkflowRunRepository(session)
        self.journals = TransactionJournalRepository(session)
        self.snapshots = RollbackSnapshotRepository(session)
        self.audit = AuditLogRepository(session)

    def rollback_run(
        self,
        *,
        context: SecurityContext,
        undo_root: Path | None = None,
    ) -> RollbackResult:
        if context.application_mode == "CLOUD" or context.firebase_uid_only:
            return RollbackResult(
                workflow_run_id=context.workflow_run_id or "",
                status="denied",
                error="CLOUD mode or Firebase identity alone cannot execute local rollback.",
            )

        if not context.workflow_run_id:
            return RollbackResult(
                workflow_run_id="",
                status="denied",
                error="Missing workflow_run_id in SecurityContext.",
            )

        run = self.runs.get_run(context.workflow_run_id)
        if run is None:
            raise EntityNotFoundError(f"WorkflowRun '{context.workflow_run_id}' not found.")

        if run.profile_id != context.authenticated_local_profile_id:
            raise CrossProfileMismatchError("Cannot rollback a WorkflowRun belonging to another profile.")

        if run.status == WorkflowRunStatus.ROLLED_BACK.value:
            return RollbackResult(
                workflow_run_id=run.id,
                status="already_rolled_back",
            )

        if run.status != WorkflowRunStatus.ROLLBACK_PENDING.value:
            self.runs.transition_status(run.id, WorkflowRunStatus.ROLLBACK_PENDING)
        self.runs.transition_status(run.id, WorkflowRunStatus.ROLLING_BACK)
        self.audit.append(
            event_type=AuditEventType.ROLLBACK_STARTED,
            workflow_run_id=run.id,
            profile_id=context.authenticated_local_profile_id,
            message="Started reverse-order transactional rollback.",
            request_id=context.request_id,
        )

        entries = self.journals.list_reversible_desc(run.id)
        items: list[RollbackItemResult] = []
        reverted_count = 0
        conflict_count = 0
        bindings = context.allowed_resource_bindings
        resolved_undo = (undo_root or Path("runtime_data/.rings_undo")).resolve(strict=False)

        for entry in entries:
            if entry.status == TransactionJournalStatus.REVERTED.value:
                items.append(
                    RollbackItemResult(
                        journal_entry_id=entry.id,
                        operation_type=entry.operation_type,
                        outcome="skipped_already_reverted",
                        detail="Entry already reverted.",
                    )
                )
                continue

            if entry.status in {
                TransactionJournalStatus.PREPARED.value,
                TransactionJournalStatus.FAILED.value,
            }:
                # Interrupted or failed mutation: clean up empty partial file/dir only if untouched
                dest_str = entry.postcondition_metadata.get("dest_path") or entry.precondition_metadata.get("dest_path")
                if dest_str:
                    p_check = self.path_guard.validate_against_bindings(dest_str, bindings)
                    if p_check.decision == PolicyDecisionType.ALLOW and p_check.canonical_path:
                        cand = Path(p_check.canonical_path)
                        if cand.exists() and cand.is_file() and cand.stat().st_size == 0:
                            cand.unlink()
                        elif cand.exists() and cand.is_dir() and not any(cand.iterdir()):
                            cand.rmdir()
                self.journals.transition_status(entry.id, TransactionJournalStatus.REVERTED)
                reverted_count += 1
                items.append(
                    RollbackItemResult(
                        journal_entry_id=entry.id,
                        operation_type=entry.operation_type,
                        outcome="reverted",
                        detail="Interrupted/failed entry cleaned up.",
                    )
                )
                continue

            outcome, detail = self._revert_applied_entry(entry, bindings, resolved_undo)
            items.append(
                RollbackItemResult(
                    journal_entry_id=entry.id,
                    operation_type=entry.operation_type,
                    outcome=outcome,
                    detail=detail,
                )
            )
            if outcome == "reverted":
                self.journals.transition_status(entry.id, TransactionJournalStatus.REVERTED)
                reverted_count += 1
            else:
                self.journals.transition_status(entry.id, TransactionJournalStatus.REVERT_FAILED)
                conflict_count += 1

        final_run_status = (
            WorkflowRunStatus.ROLLED_BACK if conflict_count == 0 else WorkflowRunStatus.ROLLBACK_FAILED
        )
        self.runs.transition_status(run.id, final_run_status)
        self.audit.append(
            event_type=AuditEventType.ROLLBACK_COMPLETED,
            severity=AuditSeverity.INFO if conflict_count == 0 else AuditSeverity.WARNING,
            workflow_run_id=run.id,
            profile_id=context.authenticated_local_profile_id,
            message=f"Rollback finished: reverted={reverted_count}, conflicts={conflict_count}.",
            structured_metadata={"reverted_count": reverted_count, "conflict_count": conflict_count},
            request_id=context.request_id,
        )

        return RollbackResult(
            workflow_run_id=run.id,
            status="rolled_back" if conflict_count == 0 else "rollback_failed",
            reverted_count=reverted_count,
            conflict_count=conflict_count,
            items=items,
        )

    def _revert_applied_entry(
        self,
        entry,
        bindings,
        resolved_undo: Path,
    ) -> tuple[Literal["reverted", "conflict", "failed"], str]:
        op = entry.operation_type
        pre = entry.precondition_metadata or {}
        post = entry.postcondition_metadata or {}

        if op in {"create_file", "copy_file", "zip_folder"}:
            dest_str = post.get("dest_path", "")
            expected_sum = post.get("dest_checksum", "")
            check = self.path_guard.validate_against_bindings(dest_str, bindings)
            if check.decision != PolicyDecisionType.ALLOW or not check.canonical_path:
                return "conflict", f"Scope validation blocked rollback: {check.message}"
            target = Path(check.canonical_path)
            if not target.exists():
                return "reverted", "Created artifact already absent."
            if expected_sum and compute_file_sha256(target) != expected_sum:
                return "conflict", "File was modified after execution; refusing to delete."
            target.unlink()
            return "reverted", f"Removed created file '{target.name}'."

        if op in {"create_single_folder", "create_multiple_folders"}:
            created_paths = list(reversed(post.get("created_paths", [])))
            for dir_str in created_paths:
                check = self.path_guard.validate_against_bindings(dir_str, bindings)
                if check.decision != PolicyDecisionType.ALLOW or not check.canonical_path:
                    return "conflict", f"Scope validation blocked directory rollback: {check.message}"
                d = Path(check.canonical_path)
                if d.exists():
                    if not d.is_dir() or any(d.iterdir()):
                        return "conflict", f"Directory '{d.name}' is not empty; refusing to delete."
                    d.rmdir()
            return "reverted", "Removed empty created folder(s)."

        if op in {"rename_file", "move_file"}:
            src_str = pre.get("src_path", "")
            dest_str = post.get("dest_path", "")
            expected_sum = post.get("dest_checksum", "")
            src_check = self.path_guard.validate_against_bindings(src_str, bindings, must_not_exist=True)
            if src_check.decision != PolicyDecisionType.ALLOW or not src_check.canonical_path:
                return "conflict", f"Original source conflict: {src_check.message}"
            dest_check = self.path_guard.validate_against_bindings(dest_str, bindings, must_exist=True)
            if dest_check.decision != PolicyDecisionType.ALLOW or not dest_check.canonical_path:
                return "conflict", f"Moved destination missing or out of scope: {dest_check.message}"
            dest_path = Path(dest_check.canonical_path)
            if expected_sum and compute_file_sha256(dest_path) != expected_sum:
                return "conflict", "Moved/renamed file was modified after execution; refusing to move back."
            src_path = Path(src_check.canonical_path)
            src_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dest_path), str(src_path))
            return "reverted", f"Restored '{dest_path.name}' to '{src_path.name}'."

        if op == "delete_file":
            src_str = pre.get("src_path", "")
            src_check = self.path_guard.validate_against_bindings(src_str, bindings, must_not_exist=True)
            if src_check.decision != PolicyDecisionType.ALLOW or not src_check.canonical_path:
                return "conflict", f"Restore destination conflict: {src_check.message}"
            snaps = self.snapshots.get_by_journal_entry(entry.id)
            backup_snap = next(
                (s for s in snaps if s.snapshot_type == SnapshotType.PRE_MUTATION_BACKUP.value),
                None,
            )
            if backup_snap is None or not backup_snap.storage_reference:
                return "conflict", "No verified recovery snapshot exists for deleted file."
            backup_path = Path(backup_snap.storage_reference).resolve(strict=False)
            if not backup_path.is_relative_to(resolved_undo) or not backup_path.exists():
                return "conflict", "Recovery snapshot file is missing or outside undo root."
            if compute_file_sha256(backup_path) != backup_snap.snapshot_checksum:
                return "conflict", "Recovery snapshot checksum mismatch."

            target = Path(src_check.canonical_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(backup_path, "rb") as rf, open(target, "xb") as wf:
                shutil.copyfileobj(rf, wf)
            if compute_file_sha256(target) != backup_snap.original_checksum:
                return "failed", "Restored file checksum verification failed."
            self.snapshots.transition_status(backup_snap.id, RollbackSnapshotStatus.RESTORED)
            return "reverted", f"Restored deleted file '{target.name}' from verified snapshot."

        return "failed", f"Unsupported rollback operation '{op}'."
