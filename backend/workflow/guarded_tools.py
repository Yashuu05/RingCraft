"""Standardised typed tool contracts and policy-guarded execution dispatcher (Phase 05 & 06)."""

from __future__ import annotations

import os
import shutil
import zipfile
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.domain.enums import (
    RollbackSnapshotStatus,
    SnapshotType,
    TransactionJournalStatus,
)
from backend.domain.hashing import compute_action_fingerprint
from backend.domain.identifiers import new_uuid
from backend.models.execution_plan import ExecutionPlan
from backend.models.hitl_approval import HITLApproval
from backend.models.permission_grant import PermissionGrant
from backend.models.workflow_version import WorkflowVersion
from backend.repositories.recovery import (
    RollbackSnapshotRepository,
    TransactionJournalRepository,
)
from backend.security.contracts import (
    EvaluationMode,
    PolicyDecisionType,
    PolicyReasonCode,
    ProposedAction,
)
from backend.security.policy_engine import DeterministicPolicyEngine
from backend.security.security_context import SecurityContext
from backend.services.rollback_service import compute_file_sha256

MAX_TEXT_READ_BYTES = 1024 * 1024  # 1 MiB
DEFAULT_MAX_SNAPSHOT_BYTES = 100 * 1024 * 1024  # 100 MiB


class _StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReadFolderDirInput(_StrictInput):
    path: str


class CreateSingleFolderInput(_StrictInput):
    path: str


class CreateMultipleFoldersInput(_StrictInput):
    base_dir: str
    subfolders: list[str] = Field(min_length=1)


class CreateFileInput(_StrictInput):
    path: str
    content: str = ""


class RenameFileInput(_StrictInput):
    src_path: str
    new_name: str


class MoveFileInput(_StrictInput):
    src_path: str
    dest_path: str


class DeleteFileInput(_StrictInput):
    path: str


class ZipFolderInput(_StrictInput):
    folder_path: str
    output_zip_path: str = ""


class CopyFileInput(_StrictInput):
    src_path: str
    dest_path: str


class ReadFileMetadataInput(_StrictInput):
    path: str


class SearchFilesInput(_StrictInput):
    path: str
    pattern: str = "*"


class ReadTextFileInput(_StrictInput):
    path: str
    max_bytes: int = Field(default=MAX_TEXT_READ_BYTES, ge=1, le=MAX_TEXT_READ_BYTES)


class CalculateChecksumInput(_StrictInput):
    path: str


class VerifyArchiveInput(_StrictInput):
    path: str


TOOL_INPUT_SCHEMAS: dict[str, type[BaseModel]] = {
    "read_folder_dir": ReadFolderDirInput,
    "create_single_folder": CreateSingleFolderInput,
    "create_multiple_folders": CreateMultipleFoldersInput,
    "create_file": CreateFileInput,
    "rename_file": RenameFileInput,
    "move_file": MoveFileInput,
    "delete_file": DeleteFileInput,
    "zip_folder": ZipFolderInput,
    "copy_file": CopyFileInput,
    "read_file_metadata": ReadFileMetadataInput,
    "search_files": SearchFilesInput,
    "read_text_file": ReadTextFileInput,
    "calculate_checksum": CalculateChecksumInput,
    "verify_archive": VerifyArchiveInput,
}

_MUTATING_ACTIONS = {
    "create_single_folder",
    "create_multiple_folders",
    "create_file",
    "rename_file",
    "move_file",
    "delete_file",
    "zip_folder",
    "copy_file",
}


class GuardedToolResult(BaseModel):
    """Structured result returned by every guarded tool invocation."""

    status: Literal["succeeded", "blocked", "failed"]
    action: str
    reason_code: str
    outputs: dict[str, Any] = Field(default_factory=dict)
    verification_evidence: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


def _has_multiple_hard_links(path: Path) -> bool:
    try:
        return path.exists() and os.lstat(path).st_nlink > 1
    except OSError:
        return True


def _dir_size_bytes(root: Path) -> int:
    if not root.exists():
        return 0
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


class GuardedToolDispatcher:
    """
    Central policy-enforced tool dispatcher with persistent transaction journaling
    and pre-mutation recovery snapshots.
    """

    def __init__(
        self,
        *,
        policy_engine: DeterministicPolicyEngine | None = None,
        session: Session | None = None,
        allow_destructive_execution: bool = False,
        undo_root: Path | None = None,
        max_snapshot_storage_bytes: int = DEFAULT_MAX_SNAPSHOT_BYTES,
    ) -> None:
        self.policy_engine = policy_engine or DeterministicPolicyEngine(session=session)
        self.session = session
        self.allow_destructive_execution = allow_destructive_execution
        self.undo_root = (undo_root or Path("runtime_data/.rings_undo")).resolve(strict=False)
        self.max_snapshot_storage_bytes = max_snapshot_storage_bytes

    def _blocked(self, action: str, reason_code: str, error: str) -> GuardedToolResult:
        return GuardedToolResult(status="blocked", action=action, reason_code=reason_code, error=error)

    def _failed(self, action: str, reason_code: str, error: str) -> GuardedToolResult:
        return GuardedToolResult(status="failed", action=action, reason_code=reason_code, error=error)

    def _begin_journal(
        self,
        context: SecurityContext,
        proposed: ProposedAction,
        *,
        src_ref: str = "",
        dest_ref: str = "",
        pre_meta: dict[str, Any] | None = None,
    ) -> str | None:
        if self.session is None or not context.workflow_run_id:
            return None
        fp = compute_action_fingerprint(
            action=proposed.action_identifier,
            parameters=proposed.parameters,
            resource_references=proposed.resource_references,
        )
        entry = TransactionJournalRepository(self.session).create_entry(
            workflow_run_id=context.workflow_run_id,
            operation_type=proposed.action_identifier,
            operation_fingerprint=fp,
            source_reference=src_ref,
            destination_reference=dest_ref,
            precondition_metadata=pre_meta or {},
            status=TransactionJournalStatus.PREPARED,
        )
        return entry.id

    def _finish_journal(
        self,
        entry_id: str | None,
        *,
        succeeded: bool,
        post_meta: dict[str, Any] | None = None,
    ) -> None:
        if self.session is None or entry_id is None:
            return
        target = TransactionJournalStatus.APPLIED if succeeded else TransactionJournalStatus.FAILED
        TransactionJournalRepository(self.session).transition_status(
            entry_id, target, postcondition_metadata=post_meta
        )

    def _capture_backup_snapshot(
        self,
        *,
        run_id: str,
        journal_entry_id: str,
        target: Path,
        resource_ref: str,
    ) -> str:
        orig_sum = compute_file_sha256(target)
        file_size = target.stat().st_size
        if _dir_size_bytes(self.undo_root) + file_size > self.max_snapshot_storage_bytes:
            raise ValueError("Snapshot storage limit exceeded.")

        run_undo_dir = (self.undo_root / run_id).resolve(strict=False)
        run_undo_dir.mkdir(parents=True, exist_ok=True)
        snap_file = run_undo_dir / f"{new_uuid()}.bak"
        with open(target, "rb") as rf, open(snap_file, "xb") as wf:
            shutil.copyfileobj(rf, wf)
        snap_sum = compute_file_sha256(snap_file)
        if snap_sum != orig_sum:
            raise ValueError("Snapshot checksum verification failed.")

        if self.session is not None:
            RollbackSnapshotRepository(self.session).create_snapshot_metadata(
                workflow_run_id=run_id,
                journal_entry_id=journal_entry_id,
                resource_reference=resource_ref,
                snapshot_type=SnapshotType.PRE_MUTATION_BACKUP,
                storage_reference=str(snap_file),
                original_checksum=orig_sum,
                snapshot_checksum=snap_sum,
                original_existed=True,
                status=RollbackSnapshotStatus.CAPTURED,
            )
        return orig_sum

    def execute(
        self,
        *,
        context: SecurityContext,
        proposed: ProposedAction,
        workflow_version: WorkflowVersion | None = None,
        execution_plan: ExecutionPlan | None = None,
        grants: list[PermissionGrant] | None = None,
        approvals: list[HITLApproval] | None = None,
    ) -> GuardedToolResult:
        schema_cls = TOOL_INPUT_SCHEMAS.get(proposed.action_identifier)
        if schema_cls is None:
            return self._blocked(
                proposed.action_identifier,
                PolicyReasonCode.UNSUPPORTED_ACTION.value,
                f"Unsupported action '{proposed.action_identifier}'.",
            )

        try:
            typed_input = schema_cls(**proposed.parameters)
        except Exception:
            return self._blocked(
                proposed.action_identifier,
                PolicyReasonCode.INVALID_ACTION_PARAMETERS.value,
                "Action parameters failed typed schema validation.",
            )

        decision = self.policy_engine.evaluate_action(
            context,
            proposed,
            EvaluationMode.EXECUTION_AUTHORIZATION,
            workflow_version=workflow_version,
            execution_plan=execution_plan,
            grants=grants,
            approvals=approvals,
        )
        if decision.decision != PolicyDecisionType.ALLOW:
            return self._blocked(proposed.action_identifier, decision.reason_code.value, decision.message)

        if proposed.action_identifier == "delete_file" and not self.allow_destructive_execution:
            return self._blocked(
                proposed.action_identifier,
                PolicyReasonCode.EXECUTION_DISABLED.value,
                "Destructive deletion execution is disabled unless recovery mode is explicitly enabled.",
            )

        guard = self.policy_engine.path_guard
        bindings = context.allowed_resource_bindings
        sens = guard.sensitive_policy
        action = proposed.action_identifier
        journal_id: str | None = None

        try:
            if action == "read_folder_dir":
                inp: ReadFolderDirInput = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_exist=True, must_be_dir=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                target = Path(reval.canonical_path)
                entries = [
                    str(p) for p in sorted(target.rglob("*"))[: self.policy_engine.config.max_inspected_entries]
                    if not p.is_symlink() and not sens.is_sensitive_path(str(p))[0]
                ]
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"entries": entries, "count": len(entries)},
                    verification_evidence={"revalidated": True, "sensitive_filtered": True},
                )

            if action == "create_single_folder":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_not_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                journal_id = self._begin_journal(context, proposed, dest_ref=reval.binding_key or "")
                Path(reval.canonical_path).mkdir(parents=True, exist_ok=False)
                self._finish_journal(journal_id, succeeded=True, post_meta={"created_paths": [reval.canonical_path]})
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"created": True},
                    verification_evidence={"revalidated": True, "journal_entry_id": journal_id},
                )

            if action == "create_multiple_folders":
                inp = typed_input  # type: ignore[assignment]
                resolved_subs: list[str] = []
                for sub in inp.subfolders:
                    sub_target = str(Path(inp.base_dir) / sub)
                    reval = guard.revalidate_path(sub_target, bindings, must_not_exist=True)
                    if reval.decision != PolicyDecisionType.ALLOW:
                        return self._blocked(action, reval.reason_code.value, reval.message)
                    resolved_subs.append(reval.canonical_path)
                journal_id = self._begin_journal(context, proposed)
                for p_str in resolved_subs:
                    Path(p_str).mkdir(parents=True, exist_ok=False)
                self._finish_journal(journal_id, succeeded=True, post_meta={"created_paths": resolved_subs})
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"created_count": len(resolved_subs)},
                    verification_evidence={"revalidated": True, "journal_entry_id": journal_id},
                )

            if action == "create_file":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_not_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                target = Path(reval.canonical_path)
                journal_id = self._begin_journal(
                    context,
                    proposed,
                    dest_ref=reval.binding_key or "",
                    pre_meta={"dest_path": str(target), "original_existed": False},
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                with open(target, "xb") as fh:
                    fh.write(inp.content.encode("utf-8"))
                dest_sum = compute_file_sha256(target)
                self._finish_journal(
                    journal_id,
                    succeeded=True,
                    post_meta={"dest_path": str(target), "dest_checksum": dest_sum},
                )
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"bytes_written": len(inp.content.encode("utf-8")), "sha256": dest_sum},
                    verification_evidence={"revalidated": True, "atomic_exclusive": True, "journal_entry_id": journal_id},
                )

            if action == "rename_file":
                inp = typed_input  # type: ignore[assignment]
                src_rev = guard.revalidate_path(inp.src_path, bindings, must_exist=True)
                if src_rev.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, src_rev.reason_code.value, src_rev.message)
                src = Path(src_rev.canonical_path)
                if _has_multiple_hard_links(src):
                    return self._blocked(action, PolicyReasonCode.REPARSE_POINT_BLOCKED.value, "Hard-linked file mutation blocked.")
                dest = src.with_name(inp.new_name)
                dest_rev = guard.revalidate_path(str(dest), bindings, must_not_exist=True)
                if dest_rev.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, dest_rev.reason_code.value, dest_rev.message)
                dest_path = Path(dest_rev.canonical_path)
                src_sum = compute_file_sha256(src)
                journal_id = self._begin_journal(
                    context,
                    proposed,
                    src_ref=src_rev.binding_key or "",
                    dest_ref=dest_rev.binding_key or "",
                    pre_meta={"src_path": str(src), "src_checksum": src_sum},
                )
                src.rename(dest_path)
                self._finish_journal(
                    journal_id,
                    succeeded=True,
                    post_meta={"dest_path": str(dest_path), "dest_checksum": src_sum},
                )
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"renamed": True},
                    verification_evidence={"revalidated": True, "journal_entry_id": journal_id},
                )

            if action == "move_file":
                inp = typed_input  # type: ignore[assignment]
                src_rev = guard.revalidate_path(inp.src_path, bindings, must_exist=True)
                if src_rev.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, src_rev.reason_code.value, src_rev.message)
                src = Path(src_rev.canonical_path)
                if _has_multiple_hard_links(src):
                    return self._blocked(action, PolicyReasonCode.REPARSE_POINT_BLOCKED.value, "Hard-linked file mutation blocked.")
                dest_cand = Path(inp.dest_path)
                if dest_cand.exists() and dest_cand.is_dir():
                    dest_cand = dest_cand / src.name
                dest_rev = guard.revalidate_path(str(dest_cand), bindings, must_not_exist=True)
                if dest_rev.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, dest_rev.reason_code.value, dest_rev.message)
                dest = Path(dest_rev.canonical_path)
                src_sum = compute_file_sha256(src)
                journal_id = self._begin_journal(
                    context,
                    proposed,
                    src_ref=src_rev.binding_key or "",
                    dest_ref=dest_rev.binding_key or "",
                    pre_meta={"src_path": str(src), "src_checksum": src_sum},
                )
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                self._finish_journal(
                    journal_id,
                    succeeded=True,
                    post_meta={"dest_path": str(dest), "dest_checksum": src_sum},
                )
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"moved": True},
                    verification_evidence={"revalidated": True, "journal_entry_id": journal_id},
                )

            if action == "copy_file":
                inp = typed_input  # type: ignore[assignment]
                src_rev = guard.revalidate_path(inp.src_path, bindings, must_exist=True)
                if src_rev.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, src_rev.reason_code.value, src_rev.message)
                src = Path(src_rev.canonical_path)
                dest_cand = Path(inp.dest_path)
                if dest_cand.exists() and dest_cand.is_dir():
                    dest_cand = dest_cand / src.name
                dest_rev = guard.revalidate_path(str(dest_cand), bindings, must_not_exist=True)
                if dest_rev.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, dest_rev.reason_code.value, dest_rev.message)
                dest = Path(dest_rev.canonical_path)
                src_sum = compute_file_sha256(src)
                journal_id = self._begin_journal(
                    context,
                    proposed,
                    src_ref=src_rev.binding_key or "",
                    dest_ref=dest_rev.binding_key or "",
                    pre_meta={"src_path": str(src), "src_checksum": src_sum, "dest_path": str(dest)},
                )
                dest.parent.mkdir(parents=True, exist_ok=True)
                with open(src, "rb") as rf, open(dest, "xb") as wf:
                    shutil.copyfileobj(rf, wf)
                dest_sum = compute_file_sha256(dest)
                self._finish_journal(
                    journal_id,
                    succeeded=True,
                    post_meta={"dest_path": str(dest), "dest_checksum": dest_sum},
                )
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"copied": True, "bytes": dest.stat().st_size, "sha256": dest_sum},
                    verification_evidence={"revalidated": True, "atomic_exclusive": True, "journal_entry_id": journal_id},
                )

            if action == "zip_folder":
                inp = typed_input  # type: ignore[assignment]
                src_rev = guard.revalidate_path(inp.folder_path, bindings, must_exist=True, must_be_dir=True)
                if src_rev.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, src_rev.reason_code.value, src_rev.message)
                dest_raw = inp.output_zip_path.strip() or f"{src_rev.canonical_path}.zip"
                dest_rev = guard.revalidate_path(dest_raw, bindings, must_not_exist=True)
                if dest_rev.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, dest_rev.reason_code.value, dest_rev.message)
                dest = Path(dest_rev.canonical_path)
                journal_id = self._begin_journal(
                    context,
                    proposed,
                    src_ref=src_rev.binding_key or "",
                    dest_ref=dest_rev.binding_key or "",
                    pre_meta={"src_path": src_rev.canonical_path, "dest_path": str(dest)},
                )
                dest.parent.mkdir(parents=True, exist_ok=True)
                archive_path = Path(shutil.make_archive(str(dest.with_suffix("")), "zip", root_dir=src_rev.canonical_path))
                zip_sum = compute_file_sha256(archive_path)
                self._finish_journal(
                    journal_id,
                    succeeded=True,
                    post_meta={"dest_path": str(archive_path), "dest_checksum": zip_sum},
                )
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"archive_name": archive_path.name, "size_bytes": archive_path.stat().st_size, "sha256": zip_sum},
                    verification_evidence={"revalidated": True, "journal_entry_id": journal_id},
                )

            if action == "delete_file":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                target = Path(reval.canonical_path)
                if _has_multiple_hard_links(target):
                    return self._blocked(action, PolicyReasonCode.REPARSE_POINT_BLOCKED.value, "Hard-linked file deletion blocked.")
                journal_id = self._begin_journal(
                    context,
                    proposed,
                    src_ref=reval.binding_key or "",
                    pre_meta={"src_path": str(target)},
                )
                if context.workflow_run_id and journal_id:
                    orig_sum = self._capture_backup_snapshot(
                        run_id=context.workflow_run_id,
                        journal_entry_id=journal_id,
                        target=target,
                        resource_ref=reval.binding_key or "",
                    )
                else:
                    return self._blocked(action, PolicyReasonCode.EXECUTION_DISABLED.value, "Snapshot context required for delete_file.")
                target.unlink()
                self._finish_journal(
                    journal_id,
                    succeeded=True,
                    post_meta={"removed": True, "original_checksum": orig_sum},
                )
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"deleted": True, "original_checksum": orig_sum},
                    verification_evidence={"revalidated": True, "snapshot_captured": True, "journal_entry_id": journal_id},
                )

            if action == "read_file_metadata":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                target = Path(reval.canonical_path)
                st = target.stat()
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"name": target.name, "size_bytes": st.st_size, "is_dir": target.is_dir()},
                    verification_evidence={"revalidated": True},
                )

            if action == "search_files":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_exist=True, must_be_dir=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                target = Path(reval.canonical_path)
                matches = [
                    str(p.relative_to(target))
                    for p in sorted(target.rglob(inp.pattern))[: self.policy_engine.config.max_inspected_entries]
                    if not p.is_symlink() and not sens.is_sensitive_path(str(p))[0]
                ]
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"matches": matches, "count": len(matches)},
                    verification_evidence={"revalidated": True, "sensitive_filtered": True},
                )

            if action == "read_text_file":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                target = Path(reval.canonical_path)
                with open(target, "rb") as fh:
                    raw = fh.read(inp.max_bytes + 1)
                truncated = len(raw) > inp.max_bytes
                text = raw[: inp.max_bytes].decode("utf-8", errors="replace")
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"content": text, "truncated": truncated},
                    verification_evidence={"revalidated": True, "bounded_bytes": inp.max_bytes},
                )

            if action == "calculate_checksum":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"sha256": compute_file_sha256(Path(reval.canonical_path))},
                    verification_evidence={"revalidated": True},
                )

            if action == "verify_archive":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                with zipfile.ZipFile(reval.canonical_path, "r") as zf:
                    bad_member = zf.testzip()
                    names = zf.namelist()[: self.policy_engine.config.max_inspected_entries]
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"valid": bad_member is None, "member_count": len(names), "members": names},
                    verification_evidence={"revalidated": True},
                )

        except FileExistsError:
            self._finish_journal(journal_id, succeeded=False)
            return self._blocked(action, PolicyReasonCode.OVERWRITE_BLOCKED.value, "Destination already exists.")
        except (OSError, ValueError) as exc:
            self._finish_journal(journal_id, succeeded=False)
            return self._failed(action, PolicyReasonCode.POLICY_EVALUATION_FAILED.value, str(exc) or "Filesystem operation failed safely.")

        return self._blocked(action, PolicyReasonCode.UNSUPPORTED_ACTION.value, "Unsupported action.")
