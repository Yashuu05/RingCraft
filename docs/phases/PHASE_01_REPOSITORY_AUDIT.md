# RingCraft — Phase 01: Repository Audit & Baseline Verification

**Phase:** 01 / 18  
**Date:** 2026-12-29  
**Project:** RingCraft (*Build Once, Share Forever: Installable Agentic Workflows for Students and Developers*)  
**Track:** INCURSION 2027 — Rogue Protocol (`RP-3`) | **Team:** Avengers_Assemble (VIT, Pune)

---

## 1. Executive Summary

This audit establishes a verified engineering baseline for the RingCraft repository prior to building the FastAPI backend across Phases 02–18.

**Key Takeaways:**
- **LangGraph Core Exists:** A 4-node `StateGraph` (`scanner -> planner -> executor -> report`) is implemented in `backend/workflow/`, backed by 8 `@tool` filesystem functions, Pydantic v2 structured output schemas, `PIIMiddleware`, `HumanInTheLoopMiddleware`, and a multi-provider LLM fallback chain (`groq -> gemini -> ollama`).
- **No Web API or Persistence Yet:** No FastAPI application, REST endpoints, or database models exist yet (`InMemorySaver` only).
- **Test Suite Blocked at Collection:** `pytest --collect-only -q` fails with **6 collection errors** in the active Python 3.14.2 environment because `langchain-groq` and `langgraph-cli` are not installed.
- **Deterministic Isolated Smoke Tests Pass:** All 8 filesystem tools and all 3 synthetic workspace scenarios (`normal`: 43 entries, `mutated`: 44 entries, `security`: 46 entries) executed cleanly in an isolated temporary directory.
- **Contradictions & Contract Mismatches Found:** `move_file` is registered in `tool_registry.py`, `tool_metadata.json`, and `PlannerAgentPrompt`, but omitted from `PlanStep.action` and `ExecutorAgent` tools. `docs/PRD.md` also states *"Ignore Rings wherever given in document"* while `docs/PROBLEM_STATEMENT.md` requires Rings.

---

## 2. Repository and Git Baseline

| Property | Observed Value |
| :--- | :--- |
| **Repository Root** | `c:\Users\bhome\OneDrive\Desktop\Hackathons\INCURSION\INCURSION_RP_3\RingCraft` |
| **Current Branch** | `main` |
| **HEAD Commit SHA** | `46468e030c98bd0b2c071883520707228b819fb0` |
| **Initial Git Status** | Clean tracked files; 2 pre-existing untracked files: `Incursion2027_RP3_Avengers_Assemble_Ringcraft.pdf`, `backend.md` |
| **Staged / Unstaged Changes (Initial)** | None |
| **Environment Template** | Neither `.env` nor `.env.example` exists in repository root |

### Directory Structure Summary
- `backend/`: `configs/` (`system_prompt.py`, `tool_metadata.json`), `security/` (`policy.py`), `synthetic/` (`generator.py`), `workflow/` (`agents.py`, `graph.py`, `nodes.py`, `response_schema.py`, `states.py`, `tool_registry.py`).
- `src/`: React 18.3.1 + TypeScript 5.6.3 + Vite 8.4.2 static landing/showcase application (`App.tsx`, `components/*`, `data/content.ts`).
- `docs/`: `PROBLEM_STATEMENT.md`, `PRD.md`, `deployment.md`, `langgraph_cli_integration.md`.
- `tests/`: `test_tools.py`, `test_workflow_v1.py`, `test_workflow_v2.py`, `unit_tests/` (`test_scanner_node.py`, `test_planner_node.py`, `test_executer_node.py`, `test_report_node.py`).
- Root Configs: `langgraph.json`, `requirements.txt`, `package.json`, `vite.config.ts`, `tsconfig.json`, `about_project.yml`.

---

## 3. Current Architecture & Execution Lifecycle

The implemented workflow in `backend/workflow/graph.py` is a linear `StateGraph(WorkflowState)`:

```text
START ──▶ scanner ──▶ planner ──▶ executor ──▶ report ──▶ END
```

1. **`scanner_node` (`nodes.py`):** Normalizes `allowed_directory` / `sensitive_directory`, invokes `ScannerAgent` (`read_folder_dir`), and updates `project_files`, `missing_files`, `scan_summary`, and `execution_logs`.
2. **`planner_node` (`nodes.py`):** Invokes `PlannerAgent` (no tools; `ToolStrategy(PlannerAiResponse)`) to produce `goal_summary` and `execution_plan` (`list[PlanStep]`).
3. **`executor_node` (`nodes.py`):** Invokes `ExecutorAgent` with the serialized `execution_plan`. If `result.get("__interrupt__")` is truthy (triggered by `HumanInTheLoopMiddleware` on `delete_file`), sets `status = "awaiting_approval"`. Otherwise records `completed_steps`, `archive_path`, `execution_logs`, and `errors`.
4. **`report_node` (`nodes.py`):** Invokes `ReportAgent` (`create_file`) to write a Markdown report and populate `report_path`, `report_summary_en`, `report_summary_hi`, and `status`.

### Graph Capability Assessment
| Capability | Status | Evidence |
| :--- | :--- | :--- |
| Conditional transitions | **Not implemented** | `graph.py` uses 5 unconditional `add_edge` calls. |
| Execution interruption | **Partially implemented** | `ExecutorAgent` has `HumanInTheLoopMiddleware` on `delete_file`; `executor_node` detects `__interrupt__` and sets `status="awaiting_approval"`, but `report_node` still runs unconditionally afterward. |
| Human approval / rejection / resume | **Not implemented** | No `Command(resume=...)` endpoint or parent-graph checkpointer (`graph = build_workflow_graph()` has `checkpointer=None`). |
| Retry | **Implemented (middleware)** | `ModelRetryMiddleware(max_retries=2)` and `ToolRetryMiddleware(max_retries=3)` in `agents.py`. |
| Cancellation / Rollback | **Not implemented** | No cancellation token or `.rings_undo/` snapshot mechanism exists. |
| Persistent checkpoints | **Not implemented** | `RingflowAgents` uses `InMemorySaver()`. |
| Adaptive replanning | **Not implemented** | Prompt mentions re-planning, but no conditional edge routes errors back to `planner`. |
| Deterministic output verification | **Not implemented** | `ReportAgent` self-reports `status` without independent filesystem verification. |

---

## 4. Module-by-Module Backend Analysis

| Module | Responsibility | Public Interfaces | Known Limitations |
| :--- | :--- | :--- | :--- |
| `backend/workflow/states.py` | Shared state schema | `WorkflowState` (`TypedDict`) | Additive `execution_logs` / `errors`; no `approval_request` or `run_id` fields. |
| `backend/workflow/response_schema.py` | Structured agent outputs | `ScannerAiResponse`, `PlanStep`, `PlannerAiResponse`, `ExecutorAiResponse`, `ReportAiResponse` | `PlanStep.action` omits `move_file`. |
| `backend/workflow/tool_registry.py` | 8 filesystem `@tool` functions | `read_folder_dir`, `create_single_folder`, `create_multiple_folders`, `create_file`, `rename_file`, `delete_file`, `zip_folder`, `move_file`, `tool_inventory` | No deterministic path-allowlist enforcement inside tools. |
| `backend/workflow/agents.py` | Agent & middleware factory | `RingflowAgents` (`ScannerAgent`, `PlannerAgent`, `ExecutorAgent`, `ReportAgent`) | Hardcodes `GROQ_MODEL = "openai/gpt-oss-120b"`, `GEMINI_MODEL = "gemini-3.6-flash"`, `OLLAMA_MODEL = "qwen3:8b"`; `ExecutorAgent` omits `move_file`; `InMemorySaver` only. |
| `backend/workflow/nodes.py` | Graph node callables | `build_workflow_nodes`, `scanner_node`, `planner_node`, `executor_node`, `report_node` | Catches exceptions into `errors` without halting downstream nodes. |
| `backend/workflow/graph.py` | Compiles `StateGraph` | `build_workflow_graph`, `graph` | Linear topology; `checkpointer=None` at module level. |
| `backend/configs/system_prompt.py` | Agent prompts | `SystemInstructions` | `PlannerAgentPrompt` advertises `move_file`, while `ExecutorAgentPrompt` omits it. |
| `backend/configs/tool_metadata.json` | Tool catalog & HITL flags | JSON (`tool_1`..`tool_8`) | Marks only `delete_file` as `if_need_human_approval: "Yes"`; file overwrite (`create_file`) is `"No"`. |
| `backend/security/policy.py` | Sensitive filename patterns | `sensitive_file_patterns`, `SENSITIVE_FILE_REGEX` | Regex filename matching only; no directory/path canonicalization logic. |
| `backend/synthetic/generator.py` | Synthetic testbed | `create_demo_workspace(scenerio=...)` | Parameter typo `scenerio`; writes to relative `demo_workspace/RingCraft_Sandbox`. |

---

## 5. Agent & LLM Provider Audit

* **Scanner Agent:** Bound to `[read_folder_dir]`, `temperature=0.1`. Relies on prompt instructions to avoid `sensitive_directory`.
* **Planner Agent:** Bound to `[]` tools, `temperature=0.2`. Outputs `PlannerAiResponse`. Dynamic in theory, but `PlanStep.action` rejects `move_file` if planned.
* **Executor Agent:** Bound to 7 tools (missing `move_file`), `temperature=0.0`. Executes plan via LLM reasoning rather than deterministic step runner—meaning LLM could theoretically deviate from `execution_plan`.
* **Report Agent:** Bound to `[create_file]`, `temperature=0.2`. Generates `summary_en` and `summary_hi`, but does not deterministically verify files on disk.
* **LLM Providers:**
  * Chain order: `ChatGroq` (`GROQ_API_KEY`) → `ChatGoogleGenerativeAI` (`GOOGLE_API_KEY` or `GEMINI_API_KEY`) → `ChatOllama` (`qwen3:8b`, always appended).
  * **Verification Status:** `Groq` (`NOT_VERIFIED` — `langchain-groq` not installed, no `.env`), `Gemini` (`NOT_VERIFIED` — no `.env`), `Ollama` (`NOT_VERIFIED` — `ollama.exe` present on system, but no model call executed in Phase 01). Note: `GEMINI_MODEL = "gemini-3.6-flash"` and `GROQ_MODEL = "openai/gpt-oss-120b"` are unverified against live provider APIs.

---

## 6. Tool Registry Audit (`move_file` Mismatch)

| Tool Name | Tool ID | Registered in `tool_registry.py` | In `tool_metadata.json` | In `PlannerAgentPrompt` | In `PlanStep.action` | Bound to `ExecutorAgent` | HITL Gate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `read_folder_dir` | `RFD001` | Yes | Yes | Yes | Yes | Yes | No |
| `create_single_folder` | `CSF001` | Yes | Yes | Yes | Yes | Yes | No |
| `create_multiple_folders` | `CMF001` | Yes | Yes | Yes | Yes | Yes | No |
| `create_file` | `CRF001` | Yes | Yes | Yes | Yes | Yes | No |
| `rename_file` | `RNF001` | Yes | Yes | Yes | Yes | Yes | No |
| `delete_file` | `DLF001` | Yes | Yes | Yes | Yes | Yes | **Yes** |
| `zip_folder` | `ZPF001` | Yes | Yes | Yes | Yes | Yes | No |
| **`move_file`** | `MVF001` | **Yes** | **Yes** | **Yes** | **NO** | **NO** | No |

**Required Future Correction (Phase 02+):** Align `PlanStep.action` and `ExecutorAgent` (or keep `move_file` disabled intentionally and remove from `PlannerAgentPrompt`) after deterministic path-policy enforcement is in place.

---

## 7. Dependency & Environment Analysis

* **Python Runtime:** `Python 3.14.2` (`C:\Users\bhome\AppData\Local\Programs\Python\Python314\python.exe`). Note: `langgraph.json` specifies `"python_version": "3.11"`.
* **Typo Fixed in Phase 01:** `requirements.txt` line 3 had `fastpai` → corrected to `fastapi`.
* **Verified Installed Versions:** `fastapi 0.115.0`, `uvicorn 0.34.3`, `sqlalchemy 2.0.46`, `pydantic 2.13.5`, `pydantic-settings 2.13.0`, `langchain 1.2.10`, `langchain-core 1.6.4`, `langgraph 1.0.8`, `langgraph-checkpoint 4.0.0`, `langchain-google-genai 4.2.1`, `langchain-ollama 1.1.0`, `pytest 8.4.2`, `python-dotenv 1.2.1`.
* **Missing from Active Environment:** `langchain-groq` (`NOT_INSTALLED`), `langgraph-cli` (`NOT_INSTALLED`), and invalid `~vicorn` distribution warning observed in `pip list`.

---

## 8. Test Baseline

* `python -m pytest --collect-only -q`: **0 tests collected, 6 collection errors** (`ModuleNotFoundError: No module named 'langchain_groq'`) across `test_workflow_v1.py`, `test_workflow_v2.py`, and all 4 files in `tests/unit_tests/`. `tests/test_tools.py` is a standalone `__main__` script with no `test_*` functions.
* **Isolated Deterministic Smoke Test (Executed in `tempfile.TemporaryDirectory()`):**
  * `create_demo_workspace` (`normal`=43, `mutated`=44, `security`=46 entries): **PASSED**.
  * All 8 tools in `tool_registry.py`: **PASSED**.
  * Schema, policy regex, and `tool_inventory` imports: **PASSED**.

---

## 9. Architectural Recommendations

1. **Fix Environment & Dependencies (Phase 02):** Create an isolated `.venv` (Python 3.11+), install `requirements.txt` cleanly, and decouple optional provider imports so tests without `langchain-groq` can run.
2. **Deterministic Policy Layer (Phase 03–04):** Enforce `Path.resolve()` allowlist/denylist checks in code before any tool mutates the filesystem.
3. **FastAPI + SQLite/SQLAlchemy Foundation (Phase 02–05):** Build local-first REST API (`http://127.0.0.1:8000`) with persistent `SqliteSaver` checkpoints and proper HITL pause/resume (`Command(resume=...)`).
4. **Rings Clarification:** Resolve `PRD.md` vs. `PROBLEM_STATEMENT.md` contradiction with organizers before finalizing package export/import specs.
