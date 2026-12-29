# RingCraft — Project Overview & Engineering Status

**Project:** RingCraft (*Build Once, Share Forever: Installable Agentic Workflows for Students and Developers*)  
**Hackathon:** INCURSION 2027 | **Track:** Rogue Protocol (`RP-3`) | **Team:** Avengers_Assemble (VIT, Pune)

---

## 1. Product Objective & Requirements
Transform natural-language user intent into personalised, adaptive, permission-controlled, verifiable, and portable agentic workflows that execute safely across Windows desktop resources:
- **P0:** Multi-step adaptive planning/execution, declared permission manifests, dry-run preview, HITL approvals for destructive/external actions, plain-language English & Hindi audit logs, rollback/undo, synthetic testbed, single-file packaging.
- **P1/P2:** FastAPI REST backend, SQLite + Firestore hybrid persistence, React/TS/Vite frontend integration (Akhilesh), workflow chaining, community gallery.

## 2. Architecture & Technology Stack
- **Hybrid Local-First Split:**
  - `LOCAL` mode (`127.0.0.1:8000`): FastAPI + SQLite/SQLAlchemy (15 domain tables, Alembic) + LangGraph (`scanner -> planner -> executor -> report`) + `DeterministicPolicyEngine` + `PathPolicyGuard`.
  - `CLOUD` mode: Stateless FastAPI + Firebase Auth + Cloud Firestore (`users`, `workflows`, `versions`, `library`) without local filesystem access.
- **Stack:** Python 3.11.9 (`.venv`), FastAPI `0.170.1`, SQLAlchemy `2.1.10`, Alembic `1.20.1`, Pydantic v2 `2.14.4`, LangChain `1.7.1`, LangGraph `1.3.6`, Firebase Admin `7.8.0`, React 18 + TypeScript + Vite.

## 3. Completed Implementation (Phases 01–04)
- **Phase 01:** Full repository audit, `fastpai` → `fastapi` fix, Rings integration discovery (`BLOCKED_MISSING_OFFICIAL_DOCUMENTATION`).
- **Phase 02:** Python 3.11 `.venv`, FastAPI factory, Pydantic Settings, SQLite connectivity, `X-RingCraft-Token` auth, confined `/api/v1/sandbox/generate`, health/capabilities endpoints.
- **Phase 03:** 15-table SQLAlchemy ORM, Alembic (`824fd2fccd0f`), 8 state machines, canonical SHA-256 hashing, 14 repositories, schema-aware `/health/ready`.
- **Phase 03B:** `APP_MODE` (`LOCAL`/`CLOUD`/`TEST`), Firebase Admin SDK layer, ID token verification, `UserProfile.firebase_uid` (`92baea5d09e5`), Firestore repos, 10 cloud endpoints, `firestore.rules`, `Dockerfile`.
- **Phase 04:** Threat model, `DeterministicPolicyEngine`, `PathPolicyGuard` (Windows lexical/UNC/device/ADS/reparse checks), `SensitiveResourcePolicy`, `RecursiveValidator`, `OperationPolicy`, `PermissionEvaluator`, `ExecutionPlanValidator`, `ApprovalEvaluator`.
- **Phase 05:** Standardised 14-tool registry (`GuardedToolDispatcher` in `backend/workflow/guarded_tools.py`), typed Pydantic v2 input/output contracts (`GuardedToolResult`), `move_file` aligned across `PlanStep`, `tool_metadata.json`, `tool_registry.py`, `ExecutorAgent`, and prompts; added `copy_file`, `read_file_metadata`, `search_files`, `read_text_file`, `calculate_checksum`, `verify_archive`; blocked legacy unguarded tools & LangGraph Studio direct execution (`LEGACY_UNGUARDED_BLOCKED`); enforced `revalidate_path()`, hard-link checks (`st_nlink > 1`), bounded reads (1 MiB), and atomic no-overwrite (`"xb"`).
- **Phase 06:** Integrated persistent `TransactionJournalEntry` (`PREPARED` → `APPLIED`/`FAILED` → `REVERTED`/`REVERT_FAILED`) and `.rings_undo/<run_id>/` `RollbackSnapshot` capture into `GuardedToolDispatcher` (with `MAX_SNAPSHOT_STORAGE_BYTES = 100 MiB`); implemented `RollbackService` (`backend/services/rollback_service.py`) supporting reverse-order rollback for `create_single_folder`, `create_multiple_folders`, `create_file`, `copy_file`, `rename_file`, `move_file`, `zip_folder`, and `delete_file` (only with verified pre-mutation snapshot), conflict detection (modified-file checksum mismatch, non-empty directories), idempotent repeated rollback, interrupted `PREPARED` cleanup, and `PathPolicyGuard` + profile ownership enforcement.
- **Phase 07:** Implemented `DeterministicScannerService` (`backend/workflow/scanner_service.py`) and structured `ScannerResult` / `EnvironmentInventory` / `InputResolution` schemas (`backend/workflow/response_schema.py`, `states.py`), performing read-only discovery strictly via `GuardedToolDispatcher`, excluding sensitive files, exposing symbolic bindings only, and resolving inputs deterministically into `FOUND`, `MISSING`, or `AMBIGUOUS` with confidence scoring and optional LLM disambiguation hook; blocked unguarded `scanner_node` execution (`LEGACY_UNGUARDED_BLOCKED`).
- **Phase 08:** Implemented `DynamicPlannerService` (`backend/workflow/planner_service.py`) and `DynamicPlanProposal` / `PlannedTaskSpec` (`response_schema.py`), converting natural-language goals + `ScannerResult` into symbolic `PortableWorkflowDefinition` and environment-specific `ExecutionPlanCreate` validated against the 14-tool registry (`TOOL_INPUT_SCHEMAS`), DAG/cycle rules, and `OperationPolicy` / `PathPolicyGuard`; handles missing/ambiguous inputs (`clarification_required`), LLM failures (`failed` without fabrication), and persists `DRAFT` workflows/plans with zero automatic approvals or grants.
- **Phase 09:** Implemented `AdaptiveWorkflowService` (`backend/workflow/adaptive_planner.py`) applying `UserProfile` preferences (`preferred_language`, `output_naming_convention` `snake_case`/`kebab-case`/`title_case`, `default_output_folder_key`), structured clarification resolution (`resolve_clarifications` rejecting fabricated paths), destination collision adaptation (`_v2` suffix), bounded replanning (`max_replan_attempts <= 3`), automatic superseding of prior `ExecutionPlan` revisions, strict manifest-expansion blocking, and cross-profile isolation without mutating the source `WorkflowVersion`.
- **Phase 10:** Implemented `DryRunService` (`backend/services/dry_run_service.py`) and authenticated local API routes (`POST /api/v1/plans/dry-run`, `POST /api/v1/plans/consent`, `POST /api/v1/plans/approve` in `backend/routers/plans.py`, omitted in `CLOUD` mode), returning structured previews (`READY` | `MISSING_CONSENT` | `BLOCKED`, affected files, destinations, permissions, risk, rollback availability), recording explicit `PermissionGrant` consent bound to `(profile_id, workflow_version_id, execution_plan_id, plan_hash)` with manifest checks, and approving only the exact previewed plan when environment bindings and hash match; updated `capabilities.dry_run = "available"` and `docs/api/openapi.v1.json`.

## 4. Current Security Limitations
- Production `delete_file` remains gated (`allow_destructive_execution=False` by default) and full workflow execution API remains `disabled` until Phases 07–11.
- Pre-operation `revalidate_path()` mitigates TOCTOU drift, but OS-level handle locking is not used.
- Firebase service account key (`incursion-ringcraft-firebase-adminsdk-fbsvc-b0f62c94e6.json`) committed in `a36b4ad` awaits owner revocation and `git rm --cached`; live Firebase remains `NOT_VERIFIED`.
- Persistent HITL graph pause/resume (Phase 11) and official Rings runtime (`BLOCKED_MISSING_OFFICIAL_DOCUMENTATION`) remain deferred/blocked.

## 5. Development Roadmap (18 Phases)
- **Done:** 01 (Audit), 02 (FastAPI/DB), 03 (Models/Migrations/Contracts), 03B (Firebase/Hybrid), 04 (Permission Engine), 05 (Guarded Tool Registry), 06 (Transaction Journal & Rollback Engine), 07 (Scanner Agent & Environment Intelligence), 08 (Dynamic Planner & Workflow Generation), 09 (Adaptive Intelligence & Personalisation), 10 (Dry-Run & Permission Consent).
- **Next (Ready):** 11 (Controlled Execution, Persistent Checkpoints & HITL Resume).
- **Upcoming:** 12 (Bilingual Audit & Reports), 13–18 (Packaging, Frontend Integration, Deployment).

## 6. Test Baseline & Pending Tasks
- **Phase 10 Baseline:** `73 passed, 0 failed, 0 skipped` (`23.46s`; `0` collection errors; live LLM providers `NOT_VERIFIED` without `.env` keys; live Firebase `NOT_VERIFIED`).
- **Phase 11 Readiness:** `READY_WITH_DOCUMENTED_LIMITATIONS` — dry-run preview, explicit permission consent, and exact-hash plan approval are verified and ready for controlled execution & persistent HITL resume in Phase 11.
