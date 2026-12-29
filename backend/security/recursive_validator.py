"""Bounded recursive directory & archive member validation."""

from __future__ import annotations

import os
from pathlib import Path

from backend.security.contracts import (
    PolicyDecisionType,
    PolicyReasonCode,
    RecursiveValidationResult,
    SecurityPolicyConfig,
)
from backend.security.path_policy import _is_reparse_point
from backend.security.sensitive_resources import SensitiveResourcePolicy


class RecursiveValidator:
    """Inspects recursive directory trees without following symlinks/junctions or exceeding limits."""

    def __init__(
        self,
        config: SecurityPolicyConfig | None = None,
        sensitive_policy: SensitiveResourcePolicy | None = None,
    ) -> None:
        self.config = config or SecurityPolicyConfig()
        self.sensitive_policy = sensitive_policy or SensitiveResourcePolicy(self.config)

    def validate_tree(
        self,
        source_dir: Path,
        *,
        output_path: Path | None = None,
        reject_on_sensitive: bool = True,
    ) -> RecursiveValidationResult:
        resolved_src = source_dir.resolve(strict=False)
        if output_path is not None:
            resolved_out = output_path.resolve(strict=False)
            if resolved_out.is_relative_to(resolved_src):
                return RecursiveValidationResult(
                    decision=PolicyDecisionType.DENY,
                    reason_code=PolicyReasonCode.RECURSIVE_SCOPE_VIOLATION,
                    message="Archive output path cannot be inside its own input directory.",
                )

        inspected = 0
        total_size = 0
        max_depth_seen = 0
        blocked_count = 0

        stack: list[tuple[Path, int]] = [(resolved_src, 0)]
        while stack:
            current_dir, depth = stack.pop()
            if depth > self.config.max_recursive_depth:
                return RecursiveValidationResult(
                    decision=PolicyDecisionType.DENY,
                    reason_code=PolicyReasonCode.RESOURCE_LIMIT_EXCEEDED,
                    message="Maximum recursive traversal depth exceeded.",
                    inspected_entries=inspected,
                    total_size_bytes=total_size,
                    max_depth_reached=depth,
                )
            max_depth_seen = max(max_depth_seen, depth)

            try:
                entries = list(os.scandir(current_dir))
            except OSError:
                return RecursiveValidationResult(
                    decision=PolicyDecisionType.DENY,
                    reason_code=PolicyReasonCode.RECURSIVE_SCOPE_VIOLATION,
                    message="Inaccessible directory encountered during recursive validation.",
                    inspected_entries=inspected,
                )

            for entry in entries:
                inspected += 1
                if inspected > self.config.max_inspected_entries:
                    return RecursiveValidationResult(
                        decision=PolicyDecisionType.DENY,
                        reason_code=PolicyReasonCode.RESOURCE_LIMIT_EXCEEDED,
                        message="Maximum inspected entry count exceeded.",
                        inspected_entries=inspected,
                        total_size_bytes=total_size,
                        max_depth_reached=max_depth_seen,
                    )

                entry_path = Path(entry.path)
                if entry.is_symlink() or _is_reparse_point(entry_path):
                    return RecursiveValidationResult(
                        decision=PolicyDecisionType.DENY,
                        reason_code=PolicyReasonCode.SYMLINK_BLOCKED,
                        message="Symlink or reparse point encountered inside recursive scope.",
                        inspected_entries=inspected,
                    )

                is_sens, sens_msg = self.sensitive_policy.is_sensitive_path(str(entry_path))
                if is_sens:
                    blocked_count += 1
                    if reject_on_sensitive:
                        return RecursiveValidationResult(
                            decision=PolicyDecisionType.DENY,
                            reason_code=PolicyReasonCode.SENSITIVE_RESOURCE_BLOCKED,
                            message=sens_msg or "Sensitive member detected inside recursive scope.",
                            inspected_entries=inspected,
                            blocked_entries_count=blocked_count,
                        )
                    continue

                if entry.is_dir(follow_symlinks=False):
                    stack.append((entry_path, depth + 1))
                elif entry.is_file(follow_symlinks=False):
                    try:
                        total_size += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        return RecursiveValidationResult(
                            decision=PolicyDecisionType.DENY,
                            reason_code=PolicyReasonCode.RECURSIVE_SCOPE_VIOLATION,
                            message="Unable to stat file during recursive validation.",
                            inspected_entries=inspected,
                        )
                    if total_size > self.config.max_aggregate_size_bytes:
                        return RecursiveValidationResult(
                            decision=PolicyDecisionType.DENY,
                            reason_code=PolicyReasonCode.RESOURCE_LIMIT_EXCEEDED,
                            message="Maximum aggregate file size limit exceeded.",
                            inspected_entries=inspected,
                            total_size_bytes=total_size,
                            max_depth_reached=max_depth_seen,
                        )

        return RecursiveValidationResult(
            decision=PolicyDecisionType.ALLOW,
            reason_code=PolicyReasonCode.POLICY_ALLOWED,
            message="Recursive scope validated.",
            inspected_entries=inspected,
            total_size_bytes=total_size,
            max_depth_reached=max_depth_seen,
            blocked_entries_count=blocked_count,
        )
