# RingCraft — Phase 01: Security Architecture Audit

**Phase:** 01 / 18  
**Date:** 2026-12-29  
**Scope:** Source-level security review of `backend/` and planned FastAPI integration.

---

## 1. Executive Summary

RingCraft currently relies heavily on **LLM system prompts** and **filename-only regex middleware** (`PIIMiddleware`) for security boundaries. While `HumanInTheLoopMiddleware` is attached to `ExecutorAgent` for `delete_file`, **deterministic path-scope enforcement (`allowed_directory` / `sensitive_directory`), overwrite protection, and parent-graph HITL resume** are not yet implemented in code.

---

## 2. Security Findings Register

### [SEC-001] No Deterministic Path Scope Enforcement (`allowed_directory` / `sensitive_directory`)
* **Severity:** `CRITICAL`
* **Affected File & Function:** `backend/workflow/tool_registry.py` (`read_folder_dir`, `create_single_folder`, `create_multiple_folders`, `create_file`, `rename_file`, `delete_file`, `zip_folder`, `move_file`), `backend/workflow/nodes.py`
* **Evidence:** `allowed_directory` and `sensitive_directory` are only interpolated into prompt strings in `nodes.py`. None of the 8 `@tool` functions in `tool_registry.py` accept or validate `allowed_directory`, `sensitive_directory`, `Path.resolve()`, `..` traversal, symlinks, Windows junctions, or UNC (`\\server\share`) paths.
* **Potential Impact:** A hallucinating or prompt-injected LLM can read, create, overwrite, zip, or delete files anywhere on the host Windows filesystem that the user account can access.
* **Recommended Remediation:** Implement a deterministic `PathPolicyGuard` using `Path(target).resolve(strict=False)` and `Path.is_relative_to()` inside a tool wrapper / execution interceptor before any tool runs; reject UNC paths and symlink/junction escapes outside `allowed_directory`.
* **Proposed Phase:** Phase 03–04 (Deterministic Policy Engine).

### [SEC-002] `create_file` Silently Overwrites Existing Files Without HITL Approval
* **Severity:** `HIGH`
* **Affected File & Function:** `backend/workflow/tool_registry.py` (`create_file`), `backend/configs/tool_metadata.json` (`CRF001`), `backend/workflow/agents.py` (`ExecutorAgent`)
* **Evidence:** `create_file` calls `file_path.write_text(content, encoding="utf-8")` unconditionally without checking `file_path.exists()`. `tool_metadata.json` sets `"if_need_human_approval": "No"` for `create_file`, and `HumanInTheLoopMiddleware` only interrupts on `delete_file`.
* **Potential Impact:** Overwriting existing project files or archives without user consent or backup violates PRD `FR-2.4` and causes irreversible data loss.
* **Recommended Remediation:** Require HITL approval (or pre-mutation snapshot + consent) when `create_file` or `zip_folder` targets an existing file, and create a pre-mutation backup in `.rings_undo/<run_id>/`.
* **Proposed Phase:** Phase 04–06 (HITL & Rollback Engine).

### [SEC-003] HITL Interrupt Does Not Halt the Parent Graph
* **Severity:** `HIGH`
* **Affected File & Function:** `backend/workflow/nodes.py` (`executor_node`), `backend/workflow/graph.py`
* **Evidence:** In `executor_node`, when `result.get("__interrupt__")` is detected, it returns `status: "awaiting_approval"`. However, `graph.py` has an unconditional edge `builder.add_edge("executor", "report")`, so `report_node` still executes immediately, potentially overwriting `status` with `"completed"` or `"failed"`. Furthermore, `graph = build_workflow_graph()` compiles with `checkpointer=None`.
* **Potential Impact:** Execution appears to continue past an unapproved `delete_file` interrupt, and there is no persisted parent-graph checkpoint to resume from.
* **Recommended Remediation:** Add conditional routing after `executor_node` (`awaiting_approval -> END` or pause), attach a persistent `SqliteSaver` checkpointer to the parent graph, and implement a resume endpoint using `Command(resume=...)`.
* **Proposed Phase:** Phase 05 (HITL Persistence & Resume).

### [SEC-004] Sensitive Data Leakage to Cloud LLM Providers (`Groq` / `Gemini`)
* **Severity:** `HIGH`
* **Affected File & Function:** `backend/workflow/agents.py` (`_build_common_middlewares`, `_build_model_chain`), `backend/security/policy.py`
* **Evidence:** `PIIMiddleware("sensitive_file", detector=SENSITIVE_FILE_REGEX, strategy="block")` matches filenames/strings against 11 regex patterns. It does not inspect file *contents* for arbitrary API keys, tokens, or personal data before `ScannerAgent` or `ReportAgent` passes workspace metadata to cloud LLMs (`ChatGroq`, `ChatGoogleGenerativeAI`).
* **Potential Impact:** Sensitive paths or file contents from non-matching filenames could be transmitted to external cloud LLM APIs.
* **Recommended Remediation:** Enforce strict `allowed_directory` scoping first, add secret-pattern scanning on file contents before LLM ingestion, and support local-only mode (`Ollama`) for sensitive workspaces.
* **Proposed Phase:** Phase 03–04.

### [SEC-005] ExecutorAgent Is Free-Form LLM-Driven Rather Than Strictly Bound to Approved Plan
* **Severity:** `MEDIUM`
* **Affected File & Function:** `backend/workflow/agents.py` (`ExecutorAgent`), `backend/workflow/nodes.py` (`executor_node`)
* **Evidence:** `executor_node` passes `execution_plan` as JSON text in a `HumanMessage` to `ExecutorAgent`, which decides which tools to call and with what arguments.
* **Potential Impact:** The LLM can alter parameters, skip dependencies, or invoke tools not in `execution_plan` (including `read_folder_dir` or `create_file` on unexpected paths).
* **Recommended Remediation:** Validate every proposed tool call against the approved `execution_plan` (or execute approved plan steps deterministically in code with parameter binding).
* **Proposed Phase:** Phase 04.

### [SEC-006] Prompt Injection via Discovered Filenames or Document Contents
* **Severity:** `MEDIUM`
* **Affected File & Function:** `backend/workflow/nodes.py` (`scanner_node`, `planner_node`), `backend/workflow/tool_registry.py` (`read_folder_dir`)
* **Evidence:** File paths returned by `read_folder_dir` are serialized directly into `PlannerAgent` prompts. Maliciously named files in an untrusted folder could inject instructions into the planner.
* **Potential Impact:** Planner could be tricked into proposing unintended file operations.
* **Recommended Remediation:** Treat discovered paths as untrusted data, delimit data blocks clearly, and enforce deterministic `PathPolicyGuard` + `PlanStep` validation so injected instructions cannot escalate privileges.
* **Proposed Phase:** Phase 03–04.

### [SEC-007] `InMemorySaver` Loses All State and HITL Approvals on Restart
* **Severity:** `MEDIUM`
* **Affected File & Function:** `backend/workflow/agents.py` (`RingflowAgents.__init__`)
* **Evidence:** `self.in_memory_saver = checkpointer or InMemorySaver()`.
* **Potential Impact:** Server restart during `awaiting_approval` loses thread state and risks duplicate execution if retried.
* **Recommended Remediation:** Use `SqliteSaver` + SQLAlchemy persistence (`workflow_runs`, `hitl_approvals`) with idempotent step tracking.
* **Proposed Phase:** Phase 02 & Phase 05.

### [SEC-008] `zip_folder` Follows Directory Traversal / Recursive Archiving Without Size or Scope Limits
* **Severity:** `LOW`
* **Affected File & Function:** `backend/workflow/tool_registry.py` (`zip_folder`)
* **Evidence:** `shutil.make_archive(base_name=base_name, format="zip", root_dir=source_dir)` archives everything under `source_dir` without excluding `sensitive_directory` subdirectories or enforcing size/depth limits.
* **Potential Impact:** Could archive sensitive files nested inside an allowed directory or exhaust disk space.
* **Recommended Remediation:** Filter out `sensitive_directory` and `SENSITIVE_FILE_REGEX` matches when building archives and enforce configurable size/count limits.
* **Proposed Phase:** Phase 04.

### [SEC-009] Future Local FastAPI Backend Security Requirements
* **Severity:** `INFORMATIONAL`
* **Affected Component:** Planned `backend/main.py` & `backend/routers/`
* **Requirements for Phase 02+:**
  * Bind local server strictly to `127.0.0.1` (loopback) by default.
  * Explicit CORS `allow_origins` (`http://localhost:5173`, `http://127.0.0.1:5173`) — never `*` with `allow_credentials=True`.
  * Local API token/CSRF protection for mutating endpoints (`/runs`, `/approvals`, `/rollback`, `/workflows/import`).
  * Server-side permission grant enforcement (never trust client-supplied `allowed_directory` blindly on imported packages).
  * Safe error responses (no stack traces or `.env` keys leaked in HTTP 500 responses).
  * Per-`run_id` / workspace locking to prevent concurrent mutation races.

---

## 3. Known Limitations of This Audit
- No live LLM adversarial prompt-injection tests were executed in Phase 01 (no `.env` keys present, and `langchain-groq` is not installed).
- Security findings are based on source-level inspection of the current repository at commit `46468e030c98bd0b2c071883520707228b819fb0`.
