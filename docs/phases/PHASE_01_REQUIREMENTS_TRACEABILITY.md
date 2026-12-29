# RingCraft — Phase 01: Requirements Traceability Matrix

**Phase:** 01 / 18  
**Date:** 2026-12-29  
**Sources Reviewed:** `docs/PROBLEM_STATEMENT.md`, `docs/PRD.md`, `Incursion2027_RP3_Avengers_Assemble_Ringcraft.pdf`, `backend.md`, `docs/deployment.md`, `docs/langgraph_cli_integration.md`, and the actual codebase.

---

## 1. Requirements Classification & Traceability Matrix

| Req ID | Priority | Requirement Description | Source Document | Existing Implementation | Implementation Evidence | Current Status | Identified Gap | Recommended Future Phase |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **REQ-01** | **P0** | Multi-step agentic planning & execution across files/folders (not fixed script) | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-1.1`) | `ScannerAgent -> PlannerAgent -> ExecutorAgent -> ReportAgent` | `backend/workflow/graph.py`, `nodes.py`, `agents.py` | `IMPLEMENTED_NOT_VERIFIED` | Live LLM run not verified (missing `langchain-groq` & `.env`); `ExecutorAgent` uses free-form LLM calls. | Phase 02–03 |
| **REQ-02** | **P0** | Context adaptation (relocated/renamed files, changed folder layout) | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-1.2`) | `PlannerAgentPrompt` mentions adaptation; `mutated` sandbox exists | `backend/configs/system_prompt.py`, `backend/synthetic/generator.py` | `PARTIALLY_IMPLEMENTED` | `move_file` omitted from `PlanStep.action` & `ExecutorAgent`; no interactive disambiguation prompt. | Phase 04 |
| **REQ-03** | **P0** | Cross-app orchestration (at least 2 apps/surfaces: filesystem + formatter/inbox) | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-1.3`) | Filesystem tools + `Synthetic_Inbox/inbox.json` | `backend/workflow/tool_registry.py`, `generator.py` | `PARTIALLY_IMPLEMENTED` | No email/inbox tool adapter or document formatter tool exists in `tool_registry.py`. | Phase 07–08 |
| **REQ-04** | **P0** | Declared permissions manifest & pre-run permission consent prompt | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-2.1`, `FR-2.2`) | `allowed_directory` / `sensitive_directory` in `WorkflowState`; `tool_metadata.json` | `backend/workflow/states.py`, `backend/configs/tool_metadata.json` | `NOT_IMPLEMENTED` | No `permissions.json` parser, consent UI API, or server-side grant enforcement. | Phase 03 & Phase 09 |
| **REQ-05** | **P0** | Dry-run preview before mutating state | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-2.3`) | None (graph runs straight through `executor`) | `backend/workflow/graph.py` | `NOT_IMPLEMENTED` | No `planner`-only dry-run endpoint or graph branch. | Phase 04 |
| **REQ-06** | **P0** | HITL approval gates for destructive/overwrite/send actions | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-2.4`) | `HumanInTheLoopMiddleware` on `delete_file` only | `backend/workflow/agents.py`, `nodes.py` | `PARTIALLY_IMPLEMENTED` | `create_file` overwrites lack HITL; parent graph continues to `report` on `__interrupt__`; no resume API. | Phase 05 |
| **REQ-07** | **P0** | Deterministic policy enforcement (block out-of-scope & sensitive actions) | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-2.5`) | `PIIMiddleware` with `SENSITIVE_FILE_REGEX` | `backend/security/policy.py`, `agents.py` | `PARTIALLY_IMPLEMENTED` | No `Path.resolve()` allowlist enforcement inside tools; relies on LLM prompts. | Phase 03 |
| **REQ-08** | **P0** | Single-file packaging & 1-step import/export (`.ringflow` / `.ringsflow`) | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-3.1`, `FR-3.2`) | None | — | `BLOCKED` | No implementation; official Rings package format unverified (`BLOCKED_MISSING_OFFICIAL_DOCUMENTATION`). | Phase 10–11 |
| **REQ-09** | **P0** | Plain-language audit log | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-4.1`) | `execution_logs` in `WorkflowState` + `workflow_report.md` | `backend/workflow/states.py`, `nodes.py` | `PARTIALLY_IMPLEMENTED` | Stored in memory only; no DB `audit_logs` table or REST endpoint. | Phase 02 & Phase 06 |
| **REQ-10** | **P0** | Rollback / Undo for reversible filesystem operations | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-4.2`) | None | — | `NOT_IMPLEMENTED` | No `.rings_undo/` snapshot journal or restore endpoint. | Phase 06 |
| **REQ-11** | **P0** | Indian language support (English + Hindi) | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-5.1`) | `report_summary_hi` in `ReportAiResponse` & `WorkflowState` | `backend/workflow/response_schema.py`, `system_prompt.py` | `PARTIALLY_IMPLEMENTED` | Report summary supports Hindi; HITL prompts and step logs are English-only. | Phase 06 & Phase 12 |
| **REQ-12** | **P0** | Synthetic data & synthetic inbox compliance | `PROBLEM_STATEMENT.md`, `PRD.md` | `create_demo_workspace` (`normal`, `mutated`, `security`) | `backend/synthetic/generator.py` | `IMPLEMENTED_AND_VERIFIED` | Missing additional edge-case scenarios (locked file, duplicate report, etc.). | Phase 08 |
| **REQ-13** | **P0** | Official Rings platform execution | `PROBLEM_STATEMENT.md` | None | `docs/RINGS_INTEGRATION.md` | `BLOCKED` | `PRD.md` says ignore Rings; no official SDK/runtime available. | TBD (Organiser input) |
| **REQ-14** | **P1** | FastAPI REST backend & SQLite/SQLAlchemy persistence | `Incursion2027...pdf`, `backend.md` | `requirements.txt` typo fixed (`fastapi`) | `requirements.txt` | `NOT_IMPLEMENTED` | No `main.py`, routers, or ORM models exist yet. | Phase 02–05 |
| **REQ-15** | **P1** | React + TypeScript frontend integration (with Akhilesh) | `Incursion2027...pdf`, `backend.md` | Static React+Vite landing page in `src/` | `src/App.tsx`, `src/data/content.ts` | `PARTIALLY_IMPLEMENTED` | No API client or interactive workflow console wired to FastAPI. | Phase 13–14 |
| **REQ-16** | **P1** | Indian language voice (Bhashini TTS/STT) | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-5.2`) | None | — | `NOT_IMPLEMENTED` | Stretch goal; no Bhashini integration. | Phase 15 |
| **REQ-17** | **P2** | Environment auto-discovery, workflow chaining, community gallery | `PROBLEM_STATEMENT.md`, `PRD.md` (`FR-1.4`, `FR-3.3`, `FR-3.4`) | None | — | `NOT_IMPLEMENTED` | Optional P2 enhancements. | Phase 16–17 |

---

## 2. Documented Contradictions (Preserved As-Is)
1. **Rings Requirement Contradiction:** `docs/PROBLEM_STATEMENT.md` mandates building on **Rings**, whereas `docs/PRD.md` line 3 states: *"IMPORTANT: For Prototype, we are not using Rings. Ignore Rings wherever given in document."*
2. **Package Extension Contradiction:** `docs/PRD.md` uses `.ringsflow`, whereas `Incursion2027_RP3_Avengers_Assemble_Ringcraft.pdf` and `backend.md` use `.ringflow`. Neither is verified as an official Rings extension.
3. **Database Contradiction:** `Incursion2027_RP3_Avengers_Assemble_Ringcraft.pdf` lists `AWS AuraDB/ DynamoDB`, `docs/deployment.md` mentions `Amazon RDS`, and our local-first architecture uses `SQLite + SQLAlchemy` initially.
4. **Python Version Contradiction:** `langgraph.json` specifies `"python_version": "3.11"`, `docs/langgraph_cli_integration.md` mentions `"3.10"`, and the local environment runs `Python 3.14.2`.
