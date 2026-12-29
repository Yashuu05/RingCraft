"""Deterministic operation-specific security policies."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.domain.enums import PermissionOperation, RiskLevel
from backend.security.contracts import PolicyDecisionType, PolicyReasonCode, ProposedAction
from backend.security.path_policy import PathPolicyGuard
from backend.security.recursive_validator import RecursiveValidator
from backend.security.security_context import TrustedResourceBinding


@dataclass(frozen=True)
class OperationSpec:
    action: str
    required_operations: tuple[PermissionOperation, ...]
    risk_level: RiskLevel
    requires_action_approval: bool


_SUPPORTED_OPERATIONS: dict[str, OperationSpec] = {
    "read_folder_dir": OperationSpec(
        action="read_folder_dir",
        required_operations=(PermissionOperation.READ,),
        risk_level=RiskLevel.LOW,
        requires_action_approval=False,
    ),
    "create_single_folder": OperationSpec(
        action="create_single_folder",
        required_operations=(PermissionOperation.CREATE,),
        risk_level=RiskLevel.LOW,
        requires_action_approval=False,
    ),
    "create_multiple_folders": OperationSpec(
        action="create_multiple_folders",
        required_operations=(PermissionOperation.CREATE,),
        risk_level=RiskLevel.LOW,
        requires_action_approval=False,
    ),
    "create_file": OperationSpec(
        action="create_file",
        required_operations=(PermissionOperation.CREATE,),
        risk_level=RiskLevel.MEDIUM,
        requires_action_approval=False,
    ),
    "rename_file": OperationSpec(
        action="rename_file",
        required_operations=(PermissionOperation.RENAME,),
        risk_level=RiskLevel.MEDIUM,
        requires_action_approval=False,
    ),
    "move_file": OperationSpec(
        action="move_file",
        required_operations=(PermissionOperation.MOVE,),
        risk_level=RiskLevel.HIGH,
        requires_action_approval=True,
    ),
    "delete_file": OperationSpec(
        action="delete_file",
        required_operations=(PermissionOperation.DELETE,),
        risk_level=RiskLevel.CRITICAL,
        requires_action_approval=True,
    ),
    "zip_folder": OperationSpec(
        action="zip_folder",
        required_operations=(PermissionOperation.READ, PermissionOperation.ARCHIVE),
        risk_level=RiskLevel.MEDIUM,
        requires_action_approval=False,
    ),
    "copy_file": OperationSpec(
        action="copy_file",
        required_operations=(PermissionOperation.COPY,),
        risk_level=RiskLevel.MEDIUM,
        requires_action_approval=False,
    ),
    "read_file_metadata": OperationSpec(
        action="read_file_metadata",
        required_operations=(PermissionOperation.READ,),
        risk_level=RiskLevel.LOW,
        requires_action_approval=False,
    ),
    "search_files": OperationSpec(
        action="search_files",
        required_operations=(PermissionOperation.READ,),
        risk_level=RiskLevel.LOW,
        requires_action_approval=False,
    ),
    "read_text_file": OperationSpec(
        action="read_text_file",
        required_operations=(PermissionOperation.READ,),
        risk_level=RiskLevel.LOW,
        requires_action_approval=False,
    ),
    "calculate_checksum": OperationSpec(
        action="calculate_checksum",
        required_operations=(PermissionOperation.READ,),
        risk_level=RiskLevel.LOW,
        requires_action_approval=False,
    ),
    "verify_archive": OperationSpec(
        action="verify_archive",
        required_operations=(PermissionOperation.READ,),
        risk_level=RiskLevel.LOW,
        requires_action_approval=False,
    ),
}


class OperationPolicy:
    """Validates action identifiers, typed parameters, source/destination paths, and recursion."""

    def __init__(
        self,
        path_guard: PathPolicyGuard | None = None,
        recursive_validator: RecursiveValidator | None = None,
    ) -> None:
        self.path_guard = path_guard or PathPolicyGuard()
        self.recursive_validator = recursive_validator or RecursiveValidator(self.path_guard.config)

    def get_spec(self, action_identifier: str) -> OperationSpec | None:
        return _SUPPORTED_OPERATIONS.get(action_identifier)

    def validate_paths_and_operation(
        self,
        proposed: ProposedAction,
        bindings: dict[str, TrustedResourceBinding],
    ) -> tuple[PolicyDecisionType, PolicyReasonCode, str, list[str]]:
        """
        Validate operation parameters, source/destination paths, and recursive bounds.
        Returns (decision, reason_code, message, matched_binding_keys).
        """
        spec = self.get_spec(proposed.action_identifier)
        if spec is None:
            return (
                PolicyDecisionType.DENY,
                PolicyReasonCode.UNSUPPORTED_ACTION,
                f"Action '{proposed.action_identifier}' is not supported.",
                [],
            )

        params: dict[str, Any] = proposed.parameters
        matched_keys: list[str] = []

        if proposed.action_identifier == "read_folder_dir":
            path = params.get("path")
            if not isinstance(path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing 'path'.", []
            res = self.path_guard.validate_directory_scope(path, bindings)
            if res.decision != PolicyDecisionType.ALLOW:
                return res.decision, res.reason_code, res.message, []
            rec = self.recursive_validator.validate_tree(Path(res.canonical_path), reject_on_sensitive=False)
            if rec.decision != PolicyDecisionType.ALLOW:
                return rec.decision, rec.reason_code, rec.message, []
            if res.binding_key:
                matched_keys.append(res.binding_key)

        elif proposed.action_identifier == "create_single_folder":
            path = params.get("path")
            if not isinstance(path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing 'path'.", []
            res = self.path_guard.validate_create_path(path, bindings)
            if res.decision != PolicyDecisionType.ALLOW:
                return res.decision, res.reason_code, res.message, []
            if res.binding_key:
                matched_keys.append(res.binding_key)

        elif proposed.action_identifier == "create_multiple_folders":
            base_dir = params.get("base_dir")
            subfolders = params.get("subfolders")
            if not isinstance(base_dir, str) or not isinstance(subfolders, list) or not subfolders:
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Invalid base_dir/subfolders.", []
            for sub in subfolders:
                if not isinstance(sub, str) or not sub.strip():
                    return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Invalid subfolder name.", []
                target = str(Path(base_dir) / sub)
                res = self.path_guard.validate_create_path(target, bindings)
                if res.decision != PolicyDecisionType.ALLOW:
                    return res.decision, res.reason_code, res.message, []
                if res.binding_key and res.binding_key not in matched_keys:
                    matched_keys.append(res.binding_key)

        elif proposed.action_identifier == "create_file":
            path = params.get("path")
            if not isinstance(path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing 'path'.", []
            res = self.path_guard.validate_write_path(path, bindings)
            if res.decision != PolicyDecisionType.ALLOW:
                return res.decision, res.reason_code, res.message, []
            if res.binding_key:
                matched_keys.append(res.binding_key)

        elif proposed.action_identifier == "rename_file":
            src_path = params.get("src_path")
            new_name = params.get("new_name")
            if not isinstance(src_path, str) or not isinstance(new_name, str) or not new_name.strip():
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Invalid src_path/new_name.", []
            if "/" in new_name or "\\" in new_name or ".." in new_name:
                return PolicyDecisionType.DENY, PolicyReasonCode.PATH_TRAVERSAL_DETECTED, "new_name must be a plain filename.", []
            src_res = self.path_guard.validate_move_source(src_path, bindings)
            if src_res.decision != PolicyDecisionType.ALLOW:
                return src_res.decision, src_res.reason_code, src_res.message, []
            dest_path = str(Path(src_res.canonical_path).with_name(new_name))
            dest_res = self.path_guard.validate_move_destination(dest_path, bindings)
            if dest_res.decision != PolicyDecisionType.ALLOW:
                return dest_res.decision, dest_res.reason_code, dest_res.message, []
            if src_res.binding_key:
                matched_keys.append(src_res.binding_key)

        elif proposed.action_identifier == "move_file":
            src_path = params.get("src_path")
            dest_path = params.get("dest_path")
            if not isinstance(src_path, str) or not isinstance(dest_path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing src_path/dest_path.", []
            src_res = self.path_guard.validate_move_source(src_path, bindings)
            if src_res.decision != PolicyDecisionType.ALLOW:
                return src_res.decision, src_res.reason_code, src_res.message, []
            dest_candidate = Path(dest_path)
            if dest_candidate.exists() and dest_candidate.is_dir():
                dest_candidate = dest_candidate / Path(src_res.canonical_path).name
            dest_res = self.path_guard.validate_move_destination(str(dest_candidate), bindings)
            if dest_res.decision != PolicyDecisionType.ALLOW:
                return dest_res.decision, dest_res.reason_code, dest_res.message, []
            for k in (src_res.binding_key, dest_res.binding_key):
                if k and k not in matched_keys:
                    matched_keys.append(k)

        elif proposed.action_identifier == "copy_file":
            src_path = params.get("src_path")
            dest_path = params.get("dest_path")
            if not isinstance(src_path, str) or not isinstance(dest_path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing src_path/dest_path.", []
            src_res = self.path_guard.validate_read_path(src_path, bindings)
            if src_res.decision != PolicyDecisionType.ALLOW:
                return src_res.decision, src_res.reason_code, src_res.message, []
            dest_candidate = Path(dest_path)
            if dest_candidate.exists() and dest_candidate.is_dir():
                dest_candidate = dest_candidate / Path(src_res.canonical_path).name
            dest_res = self.path_guard.validate_create_path(str(dest_candidate), bindings)
            if dest_res.decision != PolicyDecisionType.ALLOW:
                return dest_res.decision, dest_res.reason_code, dest_res.message, []
            for k in (src_res.binding_key, dest_res.binding_key):
                if k and k not in matched_keys:
                    matched_keys.append(k)

        elif proposed.action_identifier in {"read_file_metadata", "read_text_file", "calculate_checksum", "verify_archive"}:
            path = params.get("path")
            if not isinstance(path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing 'path'.", []
            res = self.path_guard.validate_read_path(path, bindings)
            if res.decision != PolicyDecisionType.ALLOW:
                return res.decision, res.reason_code, res.message, []
            if res.binding_key:
                matched_keys.append(res.binding_key)

        elif proposed.action_identifier == "search_files":
            path = params.get("path")
            pattern = params.get("pattern", "*")
            if not isinstance(path, str) or not isinstance(pattern, str) or not pattern.strip():
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Invalid search path/pattern.", []
            res = self.path_guard.validate_directory_scope(path, bindings)
            if res.decision != PolicyDecisionType.ALLOW:
                return res.decision, res.reason_code, res.message, []
            rec = self.recursive_validator.validate_tree(Path(res.canonical_path), reject_on_sensitive=False)
            if rec.decision != PolicyDecisionType.ALLOW:
                return rec.decision, rec.reason_code, rec.message, []
            if res.binding_key:
                matched_keys.append(res.binding_key)

        elif proposed.action_identifier == "delete_file":
            path = params.get("path")
            if not isinstance(path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing 'path'.", []
            res = self.path_guard.validate_delete_path(path, bindings)
            if res.decision != PolicyDecisionType.ALLOW:
                return res.decision, res.reason_code, res.message, []
            if res.binding_key:
                matched_keys.append(res.binding_key)

        elif proposed.action_identifier == "zip_folder":
            folder_path = params.get("folder_path")
            output_zip_path = params.get("output_zip_path", "")
            if not isinstance(folder_path, str) or not isinstance(output_zip_path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Invalid zip_folder parameters.", []
            src_res = self.path_guard.validate_archive_source(folder_path, bindings)
            if src_res.decision != PolicyDecisionType.ALLOW:
                return src_res.decision, src_res.reason_code, src_res.message, []
            dest_raw = output_zip_path.strip() or f"{src_res.canonical_path}.zip"
            dest_res = self.path_guard.validate_archive_destination(dest_raw, bindings)
            if dest_res.decision != PolicyDecisionType.ALLOW:
                return dest_res.decision, dest_res.reason_code, dest_res.message, []
            rec = self.recursive_validator.validate_tree(
                Path(src_res.canonical_path),
                output_path=Path(dest_res.canonical_path),
                reject_on_sensitive=True,
            )
            if rec.decision != PolicyDecisionType.ALLOW:
                return rec.decision, rec.reason_code, rec.message, []
            for k in (src_res.binding_key, dest_res.binding_key):
                if k and k not in matched_keys:
                    matched_keys.append(k)

        elif proposed.action_identifier == "copy_file":
            src_path = params.get("src_path")
            dest_path = params.get("dest_path")
            if not isinstance(src_path, str) or not isinstance(dest_path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing src_path/dest_path.", []
            src_res = self.path_guard.validate_read_path(src_path, bindings)
            if src_res.decision != PolicyDecisionType.ALLOW:
                return src_res.decision, src_res.reason_code, src_res.message, []
            dest_candidate = Path(dest_path)
            if dest_candidate.exists() and dest_candidate.is_dir():
                dest_candidate = dest_candidate / Path(src_res.canonical_path).name
            dest_res = self.path_guard.validate_create_path(str(dest_candidate), bindings)
            if dest_res.decision != PolicyDecisionType.ALLOW:
                return dest_res.decision, dest_res.reason_code, dest_res.message, []
            for k in (src_res.binding_key, dest_res.binding_key):
                if k and k not in matched_keys:
                    matched_keys.append(k)

        elif proposed.action_identifier in {"read_file_metadata", "read_text_file", "calculate_checksum", "verify_archive"}:
            path = params.get("path")
            if not isinstance(path, str):
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Missing 'path'.", []
            res = self.path_guard.validate_read_path(path, bindings)
            if res.decision != PolicyDecisionType.ALLOW:
                return res.decision, res.reason_code, res.message, []
            if res.binding_key:
                matched_keys.append(res.binding_key)

        elif proposed.action_identifier == "search_files":
            path = params.get("path")
            pattern = params.get("pattern", "*")
            if not isinstance(path, str) or not isinstance(pattern, str) or not pattern.strip():
                return PolicyDecisionType.DENY, PolicyReasonCode.INVALID_ACTION_PARAMETERS, "Invalid search path/pattern.", []
            res = self.path_guard.validate_directory_scope(path, bindings)
            if res.decision != PolicyDecisionType.ALLOW:
                return res.decision, res.reason_code, res.message, []
            rec = self.recursive_validator.validate_tree(Path(res.canonical_path), reject_on_sensitive=False)
            if rec.decision != PolicyDecisionType.ALLOW:
                return rec.decision, rec.reason_code, rec.message, []
            if res.binding_key:
                matched_keys.append(res.binding_key)

        return (
            PolicyDecisionType.ALLOW,
            PolicyReasonCode.POLICY_ALLOWED,
            "Operation parameters and paths validated.",
            matched_keys,
        )
