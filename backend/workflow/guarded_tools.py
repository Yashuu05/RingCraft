"""Standardised typed tool contracts and policy-guarded execution dispatcher (Phase 05)."""

from __future__ import annotations

import hashlib
import os
import shutil
import zipfile
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.models.execution_plan import ExecutionPlan
from backend.models.hitl_approval import HITLApproval
from backend.models.permission_grant import PermissionGrant
from backend.models.workflow_version import WorkflowVersion
from backend.security.contracts import (
    EvaluationMode,
    PolicyDecisionType,
    PolicyReasonCode,
    ProposedAction,
)
from backend.security.policy_engine import DeterministicPolicyEngine
from backend.security.security_context import SecurityContext

MAX_TEXT_READ_BYTES = 1024 * 1024  # 1 MiB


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
        return True  # Fail closed


class GuardedToolDispatcher:
    """
    Central policy-enforced tool dispatcher.
    Every tool invocation passes through DeterministicPolicyEngine + immediate
    PathPolicyGuard.revalidate_path() before touching the filesystem.
    """

    def __init__(
        self,
        *,
        policy_engine: DeterministicPolicyEngine | None = None,
        session: Session | None = None,
        allow_destructive_execution: bool = False,
    ) -> None:
        self.policy_engine = policy_engine or DeterministicPolicyEngine(session=session)
        self.allow_destructive_execution = allow_destructive_execution

    def _blocked(self, action: str, reason_code: str, error: str) -> GuardedToolResult:
        return GuardedToolResult(
            status="blocked",
            action=action,
            reason_code=reason_code,
            error=error,
        )

    def _failed(self, action: str, reason_code: str, error: str) -> GuardedToolResult:
        return GuardedToolResult(
            status="failed",
            action=action,
            reason_code=reason_code,
            error=error,
        )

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
            return self._blocked(
                proposed.action_identifier,
                decision.reason_code.value,
                decision.message,
            )

        if proposed.action_identifier == "delete_file" and not self.allow_destructive_execution:
            return self._blocked(
                proposed.action_identifier,
                PolicyReasonCode.EXECUTION_DISABLED.value,
                "Destructive deletion execution is disabled until Phase 06 recovery infrastructure is active.",
            )

        guard = self.policy_engine.path_guard
        bindings = context.allowed_resource_bindings
        sens = guard.sensitive_policy

        try:
            action = proposed.action_identifier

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
                Path(reval.canonical_path).mkdir(parents=True, exist_ok=False)
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"created": True},
                    verification_evidence={"revalidated": True, "exists": Path(reval.canonical_path).is_dir()},
                )

            if action == "create_multiple_folders":
                inp = typed_input  # type: ignore[assignment]
                created_count = 0
                for sub in inp.subfolders:
                    sub_target = str(Path(inp.base_dir) / sub)
                    reval = guard.revalidate_path(sub_target, bindings, must_not_exist=True)
                    if reval.decision != PolicyDecisionType.ALLOW:
                        return self._blocked(action, reval.reason_code.value, reval.message)
                    Path(reval.canonical_path).mkdir(parents=True, exist_ok=False)
                    created_count += 1
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"created_count": created_count},
                    verification_evidence={"revalidated": True},
                )

            if action == "create_file":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_not_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                target = Path(reval.canonical_path)
                target.parent.mkdir(parents=True, exist_ok=True)
                # Atomic exclusive creation ('xb') prevents TOCTOU overwrite
                with open(target, "xb") as fh:
                    fh.write(inp.content.encode("utf-8"))
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"bytes_written": len(inp.content.encode("utf-8"))},
                    verification_evidence={"revalidated": True, "atomic_exclusive": True, "exists": target.exists()},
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
                src.rename(Path(dest_rev.canonical_path))
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"renamed": True},
                    verification_evidence={"revalidated": True, "dest_exists": Path(dest_rev.canonical_path).exists()},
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
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"moved": True},
                    verification_evidence={"revalidated": True, "dest_exists": dest.exists(), "src_removed": not src.exists()},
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
                dest.parent.mkdir(parents=True, exist_ok=True)
                with open(src, "rb") as rf, open(dest, "xb") as wf:
                    shutil.copyfileobj(rf, wf)
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"copied": True, "bytes": dest.stat().st_size},
                    verification_evidence={"revalidated": True, "atomic_exclusive": True, "dest_exists": dest.exists()},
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
                dest.parent.mkdir(parents=True, exist_ok=True)
                archive_path = shutil.make_archive(str(dest.with_suffix("")), "zip", root_dir=src_rev.canonical_path)
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"archive_name": Path(archive_path).name, "size_bytes": Path(archive_path).stat().st_size},
                    verification_evidence={"revalidated": True, "archive_exists": Path(archive_path).exists()},
                )

            if action == "delete_file":
                inp = typed_input  # type: ignore[assignment]
                reval = guard.revalidate_path(inp.path, bindings, must_exist=True)
                if reval.decision != PolicyDecisionType.ALLOW:
                    return self._blocked(action, reval.reason_code.value, reval.message)
                target = Path(reval.canonical_path)
                if _has_multiple_hard_links(target):
                    return self._blocked(action, PolicyReasonCode.REPARSE_POINT_BLOCKED.value, "Hard-linked file deletion blocked.")
                target.unlink()
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"deleted": True},
                    verification_evidence={"revalidated": True, "removed": not target.exists()},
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
                h = hashlib.sha256()
                with open(reval.canonical_path, "rb") as fh:
                    while chunk := fh.read(65536):
                        h.update(chunk)
                return GuardedToolResult(
                    status="succeeded",
                    action=action,
                    reason_code=PolicyReasonCode.POLICY_ALLOWED.value,
                    outputs={"sha256": h.hexdigest()},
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
            return self._blocked(proposed.action_identifier, PolicyReasonCode.OVERWRITE_BLOCKED.value, "Destination already exists.")
        except OSError:
            return self._failed(proposed.action_identifier, PolicyReasonCode.POLICY_EVALUATION_FAILED.value, "Filesystem operation failed safely.")

        return self._blocked(proposed.action_identifier, PolicyReasonCode.UNSUPPORTED_ACTION.value, "Unsupported action.")
