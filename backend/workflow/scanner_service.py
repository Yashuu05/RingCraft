"""Deterministic read-only Scanner Service using GuardedToolDispatcher (Phase 07)."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import Session

from backend.models.execution_plan import ExecutionPlan
from backend.models.permission_grant import PermissionGrant
from backend.models.workflow_version import WorkflowVersion
from backend.security.contracts import ProposedAction
from backend.security.security_context import SecurityContext
from backend.workflow.guarded_tools import GuardedToolDispatcher
from backend.workflow.response_schema import (
    ArtifactCandidate,
    EnvironmentInventory,
    InputResolution,
    InventoryEntry,
    ScannerResult,
)

_TOKEN_SPLIT_RE = re.compile(r"[_\-\s.]+")
_PENALTY_TOKENS = {"old", "backup", "bak", "tmp", "copy", "archive", "outdated"}


def _iso_mtime(path: Path) -> str:
    try:
        ts = path.stat().st_mtime
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
    except OSError:
        return ""


def _tokenize_stem(name: str) -> set[str]:
    stem = Path(name).stem.lower()
    return {t for t in _TOKEN_SPLIT_RE.split(stem) if t}


def _score_candidate(expected_name: str, candidate_name: str) -> float:
    exp_stem = Path(expected_name).stem.lower()
    cand_stem = Path(candidate_name).stem.lower()
    seq_ratio = SequenceMatcher(None, exp_stem, cand_stem).ratio()

    exp_tokens = _tokenize_stem(expected_name)
    cand_tokens = _tokenize_stem(candidate_name)
    token_overlap = (
        len(exp_tokens & cand_tokens) / max(len(exp_tokens | cand_tokens), 1)
    )
    score = 0.55 * seq_ratio + 0.45 * token_overlap
    if Path(expected_name).suffix.lower() == Path(candidate_name).suffix.lower():
        score += 0.1
    if cand_tokens & _PENALTY_TOKENS:
        score -= 0.12
    return round(max(0.0, min(0.95, score)), 3)


class DeterministicScannerService:
    """
    Performs read-only environment discovery strictly through GuardedToolDispatcher
    and resolves workflow inputs into FOUND, MISSING, or AMBIGUOUS with confidence scores.
    """

    def __init__(
        self,
        *,
        dispatcher: GuardedToolDispatcher | None = None,
        session: Session | None = None,
    ) -> None:
        self.dispatcher = dispatcher or GuardedToolDispatcher(session=session)

    def scan_environment(
        self,
        *,
        context: SecurityContext,
        required_inputs: list[str] | None = None,
        requested_paths: list[str] | None = None,
        binding_labels: dict[str, str] | None = None,
        workflow_version: WorkflowVersion | None = None,
        execution_plan: ExecutionPlan | None = None,
        grants: list[PermissionGrant] | None = None,
        step_keys_by_binding: dict[str, str] | None = None,
        llm_disambiguator: Callable[[list[InputResolution]], dict[str, str]] | None = None,
    ) -> tuple[ScannerResult, list[str]]:
        """
        Scan authorised bindings (and validate any requested_paths) via GuardedToolDispatcher.
        Returns (ScannerResult, security_errors).
        """
        entries: list[InventoryEntry] = []
        directories: list[str] = []
        artifacts: list[str] = []
        security_errors: list[str] = []
        blocked_sensitive_count = 0
        sens_policy = self.dispatcher.policy_engine.path_guard.sensitive_policy

        # Map root paths to binding keys
        root_to_binding: dict[Path, str] = {
            Path(b.local_root_path).resolve(strict=False): key
            for key, b in context.allowed_resource_bindings.items()
        }

        targets: list[tuple[str, str]] = []
        if requested_paths:
            for raw_p in requested_paths:
                matched_key = next(
                    (
                        k
                        for r, k in root_to_binding.items()
                        if Path(raw_p).resolve(strict=False).is_relative_to(r)
                    ),
                    next(iter(context.allowed_resource_bindings.keys()), "workspace"),
                )
                targets.append((matched_key, raw_p))
        else:
            for key, binding in context.allowed_resource_bindings.items():
                targets.append((key, binding.local_root_path))

        for b_key, target_path in targets:
            step_key = (step_keys_by_binding or {}).get(b_key, context.step_key)
            res = self.dispatcher.execute(
                context=context,
                proposed=ProposedAction(
                    action_identifier="read_folder_dir",
                    step_key=step_key,
                    parameters={"path": target_path},
                    resource_references=[b_key],
                ),
                workflow_version=workflow_version,
                execution_plan=execution_plan,
                grants=grants,
            )
            if res.status != "succeeded":
                security_errors.append(f"[{res.reason_code}] {res.error or 'Scan blocked.'}")
                continue

            root_path = Path(context.allowed_resource_bindings[b_key].local_root_path).resolve(strict=False)

            # Count sensitive entries skipped inside root (for summary count only, never expose names)
            for p in root_path.rglob("*"):
                if sens_policy.is_sensitive_path(str(p))[0]:
                    blocked_sensitive_count += 1

            for raw_entry in res.outputs.get("entries", []):
                p = Path(raw_entry)
                try:
                    rel = p.relative_to(root_path).as_posix()
                except ValueError:
                    continue
                if p.is_dir():
                    directories.append(f"{b_key}/{rel}")
                    entries.append(
                        InventoryEntry(
                            binding_key=b_key,
                            relative_path=rel,
                            name=p.name,
                            item_type="directory",
                            size_bytes=0,
                            modified_at=_iso_mtime(p),
                        )
                    )
                elif p.is_file():
                    size_b = p.stat().st_size if p.exists() else 0
                    entries.append(
                        InventoryEntry(
                            binding_key=b_key,
                            relative_path=rel,
                            name=p.name,
                            item_type="file",
                            size_bytes=size_b,
                            modified_at=_iso_mtime(p),
                        )
                    )
                    if p.suffix.lower() in {".md", ".py", ".ts", ".tsx", ".json", ".zip", ".txt", ".csv"}:
                        artifacts.append(f"{b_key}/{rel}")

        env_bindings = {
            key: (binding_labels or {}).get(key, key)
            for key in context.allowed_resource_bindings.keys()
        }
        inventory = EnvironmentInventory(
            entries=entries,
            directory_structure=sorted(set(directories)),
            project_artifacts=sorted(set(artifacts)),
            environment_bindings=env_bindings,
        )

        file_entries = [e for e in entries if e.item_type == "file"]
        resolved_inputs: list[InputResolution] = []
        available_inputs: list[str] = []
        missing_inputs: list[str] = []
        ambiguous_inputs: list[str] = []
        unresolved_inputs: list[str] = []
        clarifications: list[str] = []

        for req in required_inputs or []:
            req_norm = req.replace("\\", "/").lstrip("/")
            req_name = Path(req_norm).name

            # 1. Exact relative path match
            exact_path_hits = [
                e for e in file_entries
                if e.relative_path.lower() == req_norm.lower()
                or f"{e.binding_key}/{e.relative_path}".lower() == req_norm.lower()
            ]
            if len(exact_path_hits) == 1:
                hit = exact_path_hits[0]
                cand = ArtifactCandidate(
                    binding_key=hit.binding_key,
                    relative_path=hit.relative_path,
                    name=hit.name,
                    confidence=1.0,
                    match_reason="exact_path_match",
                )
                resolved_inputs.append(
                    InputResolution(
                        input_name=req,
                        expected_path=req_norm,
                        status="FOUND",
                        selected_candidate=cand,
                        candidates=[cand],
                        clarification_required=False,
                        evidence=f"Exact match found at {hit.binding_key}/{hit.relative_path}.",
                    )
                )
                available_inputs.append(req)
                continue

            # 2. Exact filename match (possibly relocated)
            exact_name_hits = [e for e in file_entries if e.name.lower() == req_name.lower()]
            if len(exact_name_hits) == 1:
                hit = exact_name_hits[0]
                cand = ArtifactCandidate(
                    binding_key=hit.binding_key,
                    relative_path=hit.relative_path,
                    name=hit.name,
                    confidence=0.9,
                    match_reason="relocated_exact_name",
                )
                resolved_inputs.append(
                    InputResolution(
                        input_name=req,
                        expected_path=req_norm,
                        status="FOUND",
                        selected_candidate=cand,
                        candidates=[cand],
                        clarification_required=False,
                        evidence=f"Relocated exact filename found at {hit.binding_key}/{hit.relative_path}.",
                    )
                )
                available_inputs.append(req)
                continue

            if len(exact_name_hits) > 1:
                cands = [
                    ArtifactCandidate(
                        binding_key=e.binding_key,
                        relative_path=e.relative_path,
                        name=e.name,
                        confidence=0.8,
                        match_reason="duplicate_exact_name",
                    )
                    for e in exact_name_hits
                ]
                resolved_inputs.append(
                    InputResolution(
                        input_name=req,
                        expected_path=req_norm,
                        status="AMBIGUOUS",
                        selected_candidate=None,
                        candidates=cands,
                        clarification_required=True,
                        evidence=f"Found {len(cands)} duplicate files named '{req_name}'.",
                    )
                )
                ambiguous_inputs.append(req)
                unresolved_inputs.append(req)
                clarifications.append(f"Multiple copies of '{req_name}' found; please select one.")
                continue

            # 3. Fuzzy / renamed candidate ranking (never auto-select uncertain renames)
            scored: list[ArtifactCandidate] = []
            for e in file_entries:
                score = _score_candidate(req_name, e.name)
                if score >= 0.55:
                    scored.append(
                        ArtifactCandidate(
                            binding_key=e.binding_key,
                            relative_path=e.relative_path,
                            name=e.name,
                            confidence=score,
                            match_reason="fuzzy_renamed_candidate",
                        )
                    )
            scored.sort(key=lambda c: (-c.confidence, c.relative_path))

            if scored:
                resolved_inputs.append(
                    InputResolution(
                        input_name=req,
                        expected_path=req_norm,
                        status="AMBIGUOUS",
                        selected_candidate=None,
                        candidates=scored[:5],
                        clarification_required=True,
                        evidence=f"Expected '{req_name}' missing; found {len(scored)} ranked candidate(s).",
                    )
                )
                ambiguous_inputs.append(req)
                unresolved_inputs.append(req)
                clarifications.append(
                    f"'{req_name}' was not found; confirm candidate '{scored[0].relative_path}' (confidence={scored[0].confidence})."
                )
                continue

            # 4. Missing
            resolved_inputs.append(
                InputResolution(
                    input_name=req,
                    expected_path=req_norm,
                    status="MISSING",
                    selected_candidate=None,
                    candidates=[],
                    clarification_required=True,
                    evidence=f"No matching file or candidate found for '{req_norm}'.",
                )
            )
            missing_inputs.append(req)
            unresolved_inputs.append(req)
            clarifications.append(f"Required input '{req_norm}' is missing.")

        # Optional LLM disambiguator hook (only for ambiguous inputs, sanitised data only)
        if llm_disambiguator is not None and ambiguous_inputs:
            ambiguous_items = [r for r in resolved_inputs if r.status == "AMBIGUOUS"]
            suggestions = llm_disambiguator(ambiguous_items)
            for item in ambiguous_items:
                if item.input_name in suggestions:
                    item.evidence += f" (LLM note: {suggestions[item.input_name]})"

        summary = (
            f"Scanned {len(file_entries)} file(s) across {len(env_bindings)} binding(s); "
            f"{len(available_inputs)} found, {len(ambiguous_inputs)} ambiguous, {len(missing_inputs)} missing."
        )
        return (
            ScannerResult(
                inventory=inventory,
                resolved_inputs=resolved_inputs,
                unresolved_inputs=unresolved_inputs,
                available_inputs=available_inputs,
                missing_inputs=missing_inputs,
                ambiguous_inputs=ambiguous_inputs,
                clarification_requirements=clarifications,
                blocked_sensitive_count=blocked_sensitive_count,
                scan_summary=summary,
            ),
            security_errors,
        )
