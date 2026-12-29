"""Central deterministic PathPolicyGuard with Windows lexical, scope, and reparse-point checks."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path, PureWindowsPath

from backend.security.contracts import (
    PathValidationResult,
    PolicyDecisionType,
    PolicyReasonCode,
    SecurityPolicyConfig,
)
from backend.security.security_context import TrustedResourceBinding
from backend.security.sensitive_resources import SensitiveResourcePolicy

_DRIVE_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
_DRIVE_REL_RE = re.compile(r"^[A-Za-z]:(?![\\/])")
_INVALID_WIN_CHARS_RE = re.compile(r'[<>"|?*]')
_RESERVED_WIN_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


def _is_reparse_point(path: Path) -> bool:
    """Detect symlinks and Windows junctions/reparse points via lstat."""
    try:
        if path.is_symlink():
            return True
        st = os.lstat(path)
        attrs = getattr(st, "st_file_attributes", 0)
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
        return bool(attrs & reparse_flag)
    except OSError:
        # Fail closed if an existing path cannot be inspected
        return path.exists()


class PathPolicyGuard:
    """Deterministic filesystem path validator (no LLM calls, no mutations)."""

    def __init__(
        self,
        config: SecurityPolicyConfig | None = None,
        sensitive_policy: SensitiveResourcePolicy | None = None,
    ) -> None:
        self.config = config or SecurityPolicyConfig()
        self.sensitive_policy = sensitive_policy or SensitiveResourcePolicy(self.config)

    def _lexical_check(self, raw_path: str) -> tuple[PolicyReasonCode, str] | None:
        if not isinstance(raw_path, str) or not raw_path.strip():
            return PolicyReasonCode.INVALID_PATH, "Path must be a non-empty string."
        if "\x00" in raw_path:
            return PolicyReasonCode.INVALID_PATH, "Null byte is not permitted in path."

        # Device / extended-length namespaces
        if raw_path.startswith("\\\\?\\") or raw_path.startswith("\\\\.\\") or raw_path.startswith("\\??\\"):
            return PolicyReasonCode.DEVICE_PATH_BLOCKED, "Windows device or extended-length namespace is blocked."

        # UNC network paths
        if raw_path.startswith("\\\\") or raw_path.startswith("//"):
            return PolicyReasonCode.UNC_PATH_BLOCKED, "UNC network paths are blocked."

        # Drive-relative (C:foo.txt) or root-relative (\Windows\System32)
        if _DRIVE_REL_RE.match(raw_path):
            return PolicyReasonCode.INVALID_PATH, "Drive-relative paths are not permitted."
        if raw_path.startswith("\\") or raw_path.startswith("/"):
            # Allow POSIX absolute paths only if running on POSIX or temp fixtures, block Windows root-relative
            if os.name == "nt" and not Path(raw_path).is_absolute():
                return PolicyReasonCode.INVALID_PATH, "Root-relative paths are not permitted."
            if raw_path.startswith("\\"):
                return PolicyReasonCode.INVALID_PATH, "Root-relative backslash paths are not permitted."

        # Traversal segments
        segments = re.split(r"[\\/]+", raw_path)
        for idx, seg in enumerate(segments):
            if seg == "..":
                return PolicyReasonCode.PATH_TRAVERSAL_DETECTED, "Parent-directory traversal ('..') is blocked."
            if idx == 0 and _DRIVE_ABS_RE.match(raw_path):
                continue
            if not seg:
                continue
            if ":" in seg:
                return PolicyReasonCode.INVALID_PATH, "Alternate data streams or colons in path segments are blocked."
            if _INVALID_WIN_CHARS_RE.search(seg):
                return PolicyReasonCode.INVALID_PATH, "Invalid Windows filename character detected."
            if seg.endswith(".") or seg.endswith(" "):
                if seg not in {"."}:
                    return PolicyReasonCode.INVALID_PATH, "Trailing dots or spaces in path segments are blocked."
            stem = seg.split(".", 1)[0].upper()
            if stem in _RESERVED_WIN_NAMES:
                return PolicyReasonCode.DEVICE_PATH_BLOCKED, f"Reserved Windows device name '{stem}' is blocked."

        return None

    def _inspect_reparse_chain(self, candidate: Path, root: Path) -> tuple[PolicyReasonCode, str] | None:
        if _is_reparse_point(root):
            return PolicyReasonCode.REPARSE_POINT_BLOCKED, "Trusted root cannot be a symlink or reparse point."

        # Walk from root down through existing ancestors + target
        try:
            rel_parts = candidate.relative_to(root).parts
        except ValueError:
            return PolicyReasonCode.PATH_OUTSIDE_ALLOWED_SCOPE, "Path is outside trusted root."

        current = root
        for part in rel_parts:
            current = current / part
            try:
                is_link = current.is_symlink()
            except OSError:
                return PolicyReasonCode.REPARSE_POINT_BLOCKED, "Unable to inspect path component."
            if is_link:
                return PolicyReasonCode.SYMLINK_BLOCKED, "Symbolic links are blocked inside managed paths."
            if current.exists() and _is_reparse_point(current):
                return PolicyReasonCode.REPARSE_POINT_BLOCKED, "Windows junction or reparse point is blocked."
        return None

    def validate_against_bindings(
        self,
        raw_path: str,
        bindings: dict[str, TrustedResourceBinding],
        *,
        must_exist: bool = False,
        must_be_dir: bool = False,
        must_not_exist: bool = False,
    ) -> PathValidationResult:
        lex_err = self._lexical_check(raw_path)
        if lex_err is not None:
            code, msg = lex_err
            return PathValidationResult(decision=PolicyDecisionType.DENY, reason_code=code, message=msg)

        if not bindings:
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.INVALID_SECURITY_CONTEXT,
                message="No trusted resource bindings are configured.",
            )

        # Resolve candidate path safely
        try:
            candidate = Path(raw_path)
            if not candidate.is_absolute():
                return PathValidationResult(
                    decision=PolicyDecisionType.DENY,
                    reason_code=PolicyReasonCode.INVALID_PATH,
                    message="Relative paths without binding resolution are not permitted.",
                )
            resolved_candidate = candidate.resolve(strict=False)
        except OSError:
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.INVALID_PATH,
                message="Failed to resolve path safely.",
            )

        # Sensitive resource check before scope approval
        is_sens, sens_msg = self.sensitive_policy.is_sensitive_path(str(resolved_candidate))
        if is_sens:
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.SENSITIVE_RESOURCE_BLOCKED,
                message=sens_msg or "Sensitive resource is blocked.",
                sensitive_blocked=True,
            )

        # Also check raw input string for sensitive filename patterns
        is_raw_sens, raw_sens_msg = self.sensitive_policy.is_sensitive_path(raw_path)
        if is_raw_sens:
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.SENSITIVE_RESOURCE_BLOCKED,
                message=raw_sens_msg or "Sensitive resource is blocked.",
                sensitive_blocked=True,
            )

        matched_binding: TrustedResourceBinding | None = None
        matched_root: Path | None = None

        for key, binding in bindings.items():
            root_lex = self._lexical_check(binding.local_root_path)
            if root_lex is not None:
                continue
            try:
                root_path = Path(binding.local_root_path).resolve(strict=False)
            except OSError:
                continue
            if resolved_candidate.is_relative_to(root_path):
                matched_binding = binding
                matched_root = root_path
                break

        if matched_binding is None or matched_root is None:
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.PATH_OUTSIDE_ALLOWED_SCOPE,
                message="Target path is outside all approved workspace roots.",
            )

        # Inspect symlink/junction/reparse-point chain on un-resolved candidate relative to root
        try:
            # Check raw path relative to root before resolution too, to catch symlinked ancestors
            raw_abs = Path(os.path.abspath(raw_path))
            reparse_err = self._inspect_reparse_chain(raw_abs, matched_root)
            if reparse_err is not None:
                code, msg = reparse_err
                return PathValidationResult(decision=PolicyDecisionType.DENY, reason_code=code, message=msg)
        except Exception:
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.REPARSE_POINT_BLOCKED,
                message="Failed reparse-point inspection.",
            )

        if must_exist and not resolved_candidate.exists():
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.INVALID_PATH,
                message="Target path does not exist.",
            )
        if must_be_dir and resolved_candidate.exists() and not resolved_candidate.is_dir():
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.INVALID_PATH,
                message="Target path must be a directory.",
            )
        if must_not_exist and resolved_candidate.exists():
            return PathValidationResult(
                decision=PolicyDecisionType.DENY,
                reason_code=PolicyReasonCode.OVERWRITE_BLOCKED,
                message="Destination already exists; implicit overwrites are blocked.",
            )

        return PathValidationResult(
            decision=PolicyDecisionType.ALLOW,
            reason_code=PolicyReasonCode.POLICY_ALLOWED,
            message="Path validated within approved workspace scope.",
            canonical_path=str(resolved_candidate),
            binding_key=matched_binding.binding_key,
            scope_verified=True,
            sensitive_blocked=False,
        )

    def validate_read_path(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_exist=True)

    def validate_directory_scope(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_exist=True, must_be_dir=True)

    def validate_create_path(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_not_exist=True)

    def validate_write_path(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_not_exist=True)

    def validate_delete_path(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_exist=True)

    def validate_move_source(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_exist=True)

    def validate_move_destination(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_not_exist=True)

    def validate_archive_source(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_exist=True, must_be_dir=True)

    def validate_archive_destination(self, path: str, bindings: dict[str, TrustedResourceBinding]) -> PathValidationResult:
        return self.validate_against_bindings(path, bindings, must_not_exist=True)

    def revalidate_path(
        self,
        path: str,
        bindings: dict[str, TrustedResourceBinding],
        **kwargs,
    ) -> PathValidationResult:
        """Immediate pre-operation revalidation interface to mitigate TOCTOU drift."""
        return self.validate_against_bindings(path, bindings, **kwargs)
