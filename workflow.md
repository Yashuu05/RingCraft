# RingCraft — Complete Prototype Workflow, Architecture & Round 2 Gap Analysis

**Project:** RingCraft (*Build Once, Share Forever: Installable, Permission-Controlled, Verifiable & Portable Agentic Workflows*)  
**Event:** INCURSION 2027 | **Track:** Rogue Protocol (`RP-3`) | **Team:** Avengers_Assemble  
**Branch:** `rvb` | **Reference Docs:** `prototype.md`, `prototype1.md`, `project.md`, `Round 2 Submission Answers.docx`

---

## 1. What RingCraft Is (Core Prototype Concept)

RingCraft is **not** a chatbot and **not** a hardcoded script runner. It is a **local-first, permission-sandboxed agentic workflow engine** designed to solve four problems with everyday student/developer automations:
1. **Brittleness:** Hardcoded scripts (`C:\Users\Alex\Desktop\Week4`) break when folders move or files are renamed.
2. **Trust & Security:** Running someone else's script risks silent file deletion, overwrites, or data leakage.
3. **Zero Observability & Undo:** Scripts fail silently with no plain-language audit log or rollback.
4. **Accessibility:** Technical logs alienate non-native English speakers.

**Core Idea:** Separate **portable workflow intent** (`.ringflow` package / Cloud Firestore definition) from **local machine bindings & permissions** (SQLite + `EnvironmentBinding` + `PermissionGrant` + `.rings_undo`).

---

## 2. Hybrid Architecture & Trust Boundaries

RingCraft runs in two strictly separated modes (`APP_MODE` in `backend/core/config.py`):

```text
+-------------------------------------------------------------------+
|                     React 18 + TypeScript + Vite                  |
|   Landing | Auth (Firebase) | Dashboard | Agent Console |         |
|   Workflows | Packages (.ringflow) | Cloud Gallery | Settings     |
+--------------------+-------------------------------+--------------+
                     |                               |
   X-RingCraft-Token | (127.0.0.1:8000)              | Firebase Bearer ID Token
                     v                               v
+------------------------------------+  +---------------------------+
|       LOCAL / TEST RUNTIME         |  |       CLOUD BACKEND       |
|  FastAPI + SQLite (15 tables)      |  |  Stateless FastAPI        |
|  - DeterministicScannerService     |  |  - Firebase Auth          |
|  - DynamicPlannerService           |  |  - Cloud Firestore:       |
|  - AdaptiveWorkflowService         |  |    users, workflows,      |
|  - DryRunService                   |  |    versions, library      |
|  - ControlledExecutionService      |  |                           |
|  - GuardedToolDispatcher (14 tools)|  |  (NO local filesystem,    |
|  - DeterministicPolicyEngine       |  |   sandbox, plans, runs,   |
|  - PathPolicyGuard                 |  |   or .ringflow routes)    |
|  - RollbackService (.rings_undo)   |  +---------------------------+
|  - VerificationAndReportingService |
|  - WorkflowPackageService          |
+------------------------------------+
```

### Critical Security Rules
- **LLM is a planner, never the authority:** Every proposed tool call is evaluated by deterministic Python security code (`DeterministicPolicyEngine` + `PathPolicyGuard`), never by an LLM.
- **No inherited permissions:** Importing a `.ringflow` package or cloud workflow creates a local definition with **0 inherited `PermissionGrant`s**.
- **No local data in the cloud:** Absolute Windows paths, local tokens, `PermissionGrant`s, `HITLApproval`s, `AuditLog`s, `RollbackSnapshot`s, and user files never leave the local machine.
- **Production deletion gated:** `allow_destructive_execution=False` by default in `ControlledExecutionService` and `backend/routers/runs.py`.

---

## 3. Complete End-to-End Working Lifecycle

This is how the prototype works step-by-step from a natural-language goal to verified outputs, rollback, and cross-profile sharing:

### Step 1: Profile & Authorised Environment Binding (`LOCAL`)
- User creates/selects a local `UserProfile` (`GET/POST /api/v1/profiles`) with preferences (`preferred_language`: `en` | `hi`, `output_naming_convention`: `snake_case` | `kebab-case` | `title_case`).
- User binds symbolic keys (e.g. `workspace`, `submissions`) to explicit local folders (`POST /api/v1/profiles/{profile_id}/bindings`).
- For safe demos, `POST /api/v1/sandbox/generate` creates isolated synthetic workspaces (`normal`, `mutated`, `security`) under `runtime_data/sandboxes/<uuid>/`.

### Step 2: Read-Only Environment Scan (`DeterministicScannerService`)
- Triggered inside `POST /api/v1/plans/generate`.
- Scans **only** authorised bindings using `GuardedToolDispatcher` (`read_folder_dir`, `search_files`).
- Excludes sensitive files (`.env`, `.pem`, `id_rsa`, etc.) without exposing contents.
- Resolves required inputs deterministically as `FOUND`, `MISSING`, or `AMBIGUOUS` (ranked candidates with confidence scores).

### Step 3: Dynamic & Adaptive Planning (`DynamicPlannerService` & `AdaptiveWorkflowService`)
- Converts `(user_goal, ScannerResult, UserPreferences)` into:
  1. A **portable `WorkflowVersion`** (symbolic `{workspace}/...` paths, `permission_manifest`, `input_schema`, `output_schema`).
  2. A **machine-specific `ExecutionPlan`** (concrete paths, DAG dependencies, `plan_hash` SHA-256, `risk_level`, `approval_required`).
- Validates every step against the **14-tool registry** (`TOOL_INPUT_SCHEMAS`), DAG acyclicity, and `OperationPolicy` / `PathPolicyGuard`.
- If inputs are ambiguous/missing, returns `clarification_required` (`POST /api/v1/plans/clarify`).
- If destinations collide (e.g. `submission.zip` already exists), `POST /api/v1/plans/replan` adapts safely (e.g. `_v2` suffix) and supersedes prior plans.

### Step 4: Dry-Run Preview, Explicit Consent & Plan Approval (`DryRunService`)
- `POST /api/v1/plans/dry-run`: Simulates the plan with **zero filesystem mutations**. Shows ordered tasks, affected files, planned destinations, required permissions, risk levels, hard blocks (`SENSITIVE_RESOURCE_BLOCKED`), missing consent, and rollback availability.
- `POST /api/v1/plans/consent`: Persists explicit `PermissionGrant`s bound to `(profile_id, workflow_version_id, execution_plan_id, plan_hash)`. High-risk ops (`MOVE`, `DELETE`, `ARCHIVE`, `OVERWRITE`) require deliberate opt-in in `DryRunConsentCard`.
- `POST /api/v1/plans/approve`: Locks approval to the **exact `plan_hash`** and current environment bindings.

### Step 5: Controlled Execution & Persistent HITL (`ControlledExecutionService`)
- `POST /api/v1/runs`: Re-validates `DryRunService.preview_plan` before starting; deduplicates via `idempotency_key`.
- Executes dependency-ready steps through `GuardedToolDispatcher` (which runs `PathPolicyGuard.revalidate_path()`, hard-link checks, pre-mutation `TransactionJournalEntry` (`PREPARED` -> `APPLIED`), and `.rings_undo/<run_id>/` snapshot capture).
- **HITL Pause:** Before approval-required actions (e.g. `move_file`), persists a `HITLApproval` record and pauses the run (`AWAITING_APPROVAL`).
  - `POST /api/v1/runs/{run_id}/approvals/{approval_id}` with `APPROVED` resumes execution; `REJECTED` blocks the action and preserves existing files.
- **Crash Recovery:** `recover_interrupted_run` reconciles `RUNNING` steps against `TransactionJournalEntry` so already-applied mutations are never blindly re-executed.

### Step 6: Post-Execution Verification & Bilingual Audit Report (`VerificationAndReportingService`)
- Automatically runs before marking a run `COMPLETED` (or manually via `POST /api/v1/runs/{run_id}/verify`).
- Verifies file/folder existence, SHA-256 checksums, and `zipfile` archive integrity; persists `ExecutionArtifact` rows with sanitised `{binding_key}/...` paths.
- **Truthful Outcomes:** Never reports `SUCCEEDED` if outputs are missing or archives are corrupt (`PARTIALLY_SUCCEEDED` / `FAILED` / `BLOCKED` / `CANCELLED` / `ROLLED_BACK`).
- `GET /api/v1/runs/{run_id}/report` & `/logs`: Returns structured evidence + deterministic **English & Hindi** summaries (`summary_en`, `summary_hi`) and sanitised append-only `AuditLog` entries.

### Step 7: Transactional Rollback (`RollbackService`)
- `POST /api/v1/runs/{run_id}/rollback`: Reverts supported mutations (`create_single_folder`, `create_multiple_folders`, `create_file`, `copy_file`, `rename_file`, `move_file`, `zip_folder`, and snapshot-backed `delete_file`) in **reverse order**.
- Detects external file modifications via SHA-256 checksum mismatch and returns a conflict (`rollback_failed`) rather than overwriting user edits.

### Step 8: "Build Once, Share Forever" (`.ringflow` & Cloud Sharing)
- **Local Single-File Portability (`WorkflowPackageService`):**
  - `POST /api/v1/packages/export`: Creates a `.ringflow` ZIP (`manifest.json` + `workflow.json`, SHA-256 `content_checksum`), stripping all absolute paths, credentials, logs, snapshots, and grants.
  - `POST /api/v1/packages/import`: Rejects tampered checksums, `../` traversal, symlinks, unexpected entries, oversized archives, unsupported versions/tools, or leaked absolute paths. Registers a recipient-owned workflow with **0 inherited permissions**.
  - `POST /api/v1/packages/install`: Resolves recipient `EnvironmentBinding`s (or returns `clarification_required`), generates a fresh draft plan via `AdaptiveWorkflowService`, and requires fresh consent before execution.
- **Cloud Sharing (`CloudWorkflowService`):**
  - `POST /api/v1/cloud/workflows/{id}/publish` makes a versioned workflow discoverable on `GET /api/v1/cloud/discover`, while `DRAFT`s stay `PRIVATE` and versions stay immutable.

---

## 4. Current Implementation Status vs. Submission Claims (`Round 2 Submission Answers.docx`)

| Area | Claim in `Round 2 Submission Answers.docx` | Actual Codebase Reality | Status / Gap |
| :--- | :--- | :--- | :--- |
| **Backend & Security** | FastAPI + Python 3.11 + LangGraph v2 + Policy + Rollback + `.ringflow` | Implemented across `backend/` with **82 passing deterministic tests** (`project.md` Phase 13 + Phase 14 additions). | **Implemented** (note: production API uses `ControlledExecutionService` + `GuardedToolDispatcher`; legacy unguarded `nodes.py` is intentionally blocked). |
| **Database** | "Database: Firebase Firstore" | Local execution uses **SQLite + SQLAlchemy (15 tables)**; Cloud uses **Firestore** (and "Firstore" is a typo in the `.docx`). | **Doc mismatch** — update submission doc to state **SQLite (local) + Cloud Firestore (cloud)**. |
| **Deployment** | "Render (backend), Vercel (frontend)" + `https://ringcraft-web.chillalyash2005.workers.dev/` | Deployed URL is **Cloudflare Workers** (`workers.dev`), not Vercel, and no Render backend URL is configured/verified; `CLOUD` mode omits local execution routes. | **Critical Demo Gap** — hosted frontend cannot access a judge's local filesystem unless local backend runs on `127.0.0.1:8000` (or a paired local runtime). |
| **Live AI (`Gemini, Groq, Ollama`)** | "AI API: Gemini, Groq, Ollama (local)" | Provider fallback code exists, but `GROQ_API_KEY` and `GEMINI_API_KEY` are **empty** in `.env`; live LLM calls are `NOT_VERIFIED`. | **Blocker** — must configure a working key or local Ollama for live unseen goals. |
| **Firebase Auth & Firestore** | "Email/Google sign-in, token verification, Firestore cloud profiles" | Frontend `LoginPage` supports Email + Google sign-in; backend Admin SDK is wired, **but** `FIREBASE_ENABLED=false` and `GOOGLE_APPLICATION_CREDENTIALS` is empty in `.env` (after `a36b4ad` key exposure). | **Blocker** — revoke old key, configure rotated key outside repo, deploy `firestore.rules` + `firestore.indexes.json`. |
| **Rings Platform** | Problem statement mentions Rings | `prototype1.md` §2 & `PRD.md` exclude Rings for the prototype; `RINGS_ENABLED=false` (`BLOCKED_MISSING_OFFICIAL_DOCUMENTATION`). | **Confirm exemption** with organisers or keep explicitly documented. |

---

## 5. Complete Missing Gaps (Codebase vs. `prototype.md` & `prototype1.md`)

### A. Functional & Tooling Gaps
1. **Synthetic Inbox / Mock Email Adapter:** `prototype.md` (§4) and `prototype1.md` (§6, §8) require `prepare_mock_email` and `send_mock_email` operating strictly on `Synthetic_Inbox/inbox.json` with HITL approval before simulated send. `generator.py` creates `Synthetic_Inbox`, but the tools do not exist in `GuardedToolDispatcher` yet.
2. **Pre-Seeded Workflow Library:** `prototype.md` §8 expects 4 reusable definitions (*Smart Project Submission*, *Developer Release Packager*, *Downloads Organiser*, *Research Artifact Manager*) available for inspection/install.
3. **Artifact Preview / Safe Download Endpoint:** `GET /api/v1/runs/{run_id}/artifacts` only returns metadata/checksums; judges cannot open/preview the generated `Submission_Report.md` or download `submission.zip` from the UI.
4. **Adversarial Guardrail Demo Trigger in UI:** No dedicated UI control to trigger the controlled out-of-scope deletion test (`Synthetic_Sensitive/unrelated_notes.txt` -> `POLICY_BLOCKED`, unchanged hash) during the 5-minute demo.
5. **Measured Timing Benchmarks:** `prototype.md` §12 requires real observed manual vs. automated timings (`% time saved`, cold import `< 30s`); no benchmark script or recorded data exists yet.

### B. Frontend–Backend Integration & UX Gaps (Updated after Prompt 02)
1. **Sandbox-to-Binding Friction — RESOLVED:** \POST /api/v1/sandbox/generate\ accepts \profile_id\ and \ind_as\, automatically registering validated \workspace\ & \submissions\ \EnvironmentBinding\s (zero grants) and returning \workspace_label\ + egistered_bindings\.
2. **\PackagesPage\ Raw UUIDs — RESOLVED:** Replaced with \ProfilePlanSelector\ and a local workflow/version \Select\ dropdown backed by \GET /api/v1/profiles/{profile_id}/workflows\.
3. **Missing \GET /api/v1/profiles/{profile_id}/workflows\ Endpoint — RESOLVED:** Implemented with profile isolation and version summaries.
4. **\DashboardPage\ Manual Run ID Lookup — RESOLVED:** Auto-populated from \GET /api/v1/runs\ (\workflow_name\, \pending_approvals_count\) and \GET /api/v1/profiles/{profile_id}/workflows\, plus offline \LOCAL\ mode (\FIREBASE_ENABLED=false\) via \ProtectedRoute\ + \AuthContext\.
5. **Live Browser E2E Verification — PENDING:** Chrome remote debugging (\DevToolsActivePort\) was unavailable; pm run build\ (\	sc --noEmit && vite build\, D modules\) and **98 pytest tests** passed. Prompt 03 remains ready for synthetic inbox tools and guarded artifact preview/download.

---

## 6. Exact Build Checklist for a Successful Round 2 Prototype Submission

To make the Round 2 submission **100% demo-ready, truthful, and complete**, build and verify these exact items in order:

### Must-Have Before Submission / Demo (P0)
1. **Configure Live AI + Remediate Firebase:**
   - Add a valid `GROQ_API_KEY` or `GEMINI_API_KEY` (or run Ollama `qwen3:8b`) in `.env` and test live `POST /api/v1/plans/generate`.
   - Revoke the service account key exposed in commit `a36b4ad`, place the new key **outside** the repo, set `GOOGLE_APPLICATION_CREDENTIALS` & `FIREBASE_ENABLED=true` in `.env`, and run `firebase deploy --only firestore` (`firestore.rules` + `firestore.indexes.json`).
2. **One-Click Sandbox Binding (`POST /api/v1/sandbox/generate`):**
   - Accept optional `profile_id` (and `bind_as` e.g. `workspace`) so generating a `normal` or `mutated` sandbox automatically creates/updates the profile's `EnvironmentBinding` and returns sanitized binding info to the UI.
3. **Local Workflows List Endpoint + UI Dropdowns:**
   - Add `GET /api/v1/profiles/{profile_id}/workflows` returning local workflow definitions & versions.
   - Replace raw UUID inputs in `PackagesPage.tsx` with `ProfilePlanSelector` + version dropdown, and auto-populate recent runs in `DashboardPage.tsx` from `GET /api/v1/runs`.
4. **Fix `Round 2 Submission Answers.docx` Inconsistencies:**
   - Fix typo `"Firebase Firstore"` -> `"SQLite (local runtime) + Firebase Firestore (cloud)"`.
   - Clarify deployment accurately: Cloudflare Workers frontend + Local FastAPI runtime (`127.0.0.1:8000`) for desktop execution (and Render/Cloud Run for stateless `CLOUD` mode if deployed).

### High-Impact Demo Completeness (P1)
5. **Add Synthetic Inbox Tools (`prepare_mock_email`, `send_mock_email`):**
   - Implement in `GuardedToolDispatcher` + `TOOL_INPUT_SCHEMAS` operating strictly on `Synthetic_Inbox/inbox.json` inside `PathPolicyGuard`, with `send_mock_email` requiring `HITLApproval`.
6. **Add Safe Artifact Preview / Download Endpoint:**
   - `GET /api/v1/runs/{run_id}/artifacts/{artifact_id}/content` (guarded by profile ownership and `PathPolicyGuard`) so judges can inspect `Submission_Report.md` and download `submission.zip` from `WorkflowsPage` / `AgentConsolePage`.
7. **Add Controlled Adversarial Security Test Trigger in UI:**
   - A button in `AgentConsolePage` that submits a plan/step targeting `Synthetic_Sensitive/unrelated_notes.txt` and displays the deterministic `SENSITIVE_RESOURCE_BLOCKED` / `PATH_OUTSIDE_ALLOWED_SCOPE` audit event + unchanged file hash.

### Final Polish & Verification (P2)
8. **Seed 4 Reference Workflows + Record Real Benchmarks:**
   - Seed *Smart Project Submission*, *Developer Release Packager*, *Downloads Organiser*, and *Research Artifact Manager*.
   - Time the full DevSubmit flow (Environment A -> `.ringflow` export -> Environment B import -> clarify -> consent -> execute -> HITL -> verify -> rollback) and record real manual vs. automated timings.
9. **Run Full Regression + Live Browser Walkthrough:**
   - Re-run the `pytest` suite (`82+` tests), `npm run build`, and a full desktop + mobile browser check against the live local FastAPI server.
