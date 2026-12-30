# RingCraft — Build Once, Share Forever

**Installable, Permission-Controlled, Verifiable & Portable Agentic Workflows for Students and Developers**

> **Hackathon:** INCURSION 2027 | **Track:** Rogue Protocol (`RP-3`) | **Team:** Avengers_Assemble (VIT, Pune)

RingCraft transforms natural-language user intent into personalised, adaptive, permission-controlled, and verifiable desktop workflows. Workflows are planned against local environment bindings, previewed via dry-run before any mutation, guarded by deterministic filesystem policies and persistent Human-in-the-Loop (HITL) approvals, verified post-execution with bilingual (English & Hindi) audit reports, and packaged as portable `.ringflow` bundles or shared via Cloud Firestore without leaking local paths, secrets, or permissions.

---

## 1. Architecture Overview

RingCraft uses a **hybrid local-first architecture** with strict separation between local desktop execution and cloud workflow sharing:

- **`LOCAL` / `TEST` Mode (`127.0.0.1:8000`):**
  - **FastAPI + SQLite / SQLAlchemy (15 domain tables, Alembic migrations)**
  - **Security & Policy Engine:** `DeterministicPolicyEngine`, `PathPolicyGuard` (lexical, UNC, device-path, ADS, symlink/reparse-point checks), `SensitiveResourcePolicy`, `PermissionEvaluator`, `ExecutionPlanValidator`, `ApprovalEvaluator`
  - **14 Guarded Filesystem Tools (`GuardedToolDispatcher`):** `read_folder_dir`, `create_single_folder`, `create_multiple_folders`, `create_file`, `rename_file`, `move_file`, `delete_file` (gated by `allow_destructive_execution=False`), `zip_folder`, `copy_file`, `read_file_metadata`, `search_files`, `read_text_file`, `calculate_checksum`, `verify_archive`
  - **Transaction Journal & Rollback:** Pre-mutation `TransactionJournalEntry` + `.rings_undo/<run_id>/` snapshots supporting reverse-order rollback with conflict detection
  - **Agentic Lifecycle:**
    ```text
    Natural-Language Goal
      -> DeterministicScannerService (read-only discovery, FOUND/MISSING/AMBIGUOUS)
      -> DynamicPlannerService & AdaptiveWorkflowService (symbolic bindings, preferences, DAG)
      -> DryRunService (zero-mutation preview, explicit PermissionGrant consent, plan-hash approval)
      -> ControlledExecutionService (dependency-ordered execution, persistent HITL pause/resume, recovery)
      -> VerificationAndReportingService (checksums, ZIP verification, ExecutionArtifact, en/hi report)
      -> WorkflowPackageService (.ringflow export/import/install with zero inherited grants)
    ```
- **`CLOUD` Mode:**
  - Stateless FastAPI + **Firebase Authentication** + **Cloud Firestore** (`users`, `workflows`, `versions`, `library`)
  - Local execution, sandbox, plan, and `.ringflow` filesystem routes are omitted in `CLOUD` mode (`404`).

---

## 2. Repository Structure

```text
RingCraft/
├── backend/
│   ├── main.py                     # FastAPI app factory (mode-gated routers & middleware)
│   ├── core/                       # Config (Pydantic Settings), SQLite DB, auth, logging, exceptions
│   ├── domain/                     # Enums, state machines, canonical SHA-256 hashing, exceptions
│   ├── models/                     # 15 SQLAlchemy 2.x ORM models
│   ├── repositories/               # SQLite & Firestore repositories
│   ├── schemas/                    # Pydantic v2 request/response & .ringflow contracts
│   ├── security/                   # PathPolicyGuard, SensitiveResourcePolicy, DeterministicPolicyEngine
│   ├── services/                   # Execution, Dry-Run, Rollback, Reporting, Package, Cloud services
│   ├── routers/                    # health, capabilities, sandbox, profiles, plans, runs, packages, cloud
│   ├── integrations/firebase/      # Firebase Admin SDK lifecycle, token verification, Firestore client
│   ├── synthetic/                  # Synthetic workspace generator (normal, mutated, security)
│   └── workflow/                   # LangGraph graph, agents, guarded tools, scanner, planner, adaptive
├── migrations/                     # Alembic migrations (824fd2fccd0f -> 92baea5d09e5)
├── src/                            # React 18 + TypeScript + Vite frontend
│   ├── api/                        # Typed REST clients (auth, dashboard, workflows, gallery, packages, cache)
│   ├── components/                 # Landing sections, AppShell, AgentPipelineView, DryRunConsentCard, ProfilePlanSelector, etc.
│   ├── context/                    # AuthContext (Firebase + local token) & ThemeContext
│   ├── design-system/              # Reusable UI primitives, skeletons, toasts, form controls, checkmark draw
│   ├── lib/firebase.ts             # Firebase Web SDK (Auth + Firestore)
│   └── pages/                      # Auth, Onboarding, Dashboard, Workflows, Agent Console, Gallery, Packages, Settings
├── tests/                          # Unit, integration, and deterministic workflow v1 tests
├── docs/                           # Architecture, security threat model, OpenAPI specs, API contracts
├── firestore.rules                 # Least-privilege Firestore security rules
├── firestore.indexes.json          # Composite indexes for owner & public workflow queries
├── firebase.json                   # Firestore & Firebase Emulator configuration
├── alembic.ini                     # Alembic configuration
├── langgraph.json                  # LangGraph Studio / CLI configuration (Python 3.11)
├── requirements.txt                # Pinned Python dependencies
├── package.json                    # Frontend dependencies & Vite scripts
└── project.md                      # Consolidated phase-by-phase engineering status
```

---

## 3. Prerequisites

- **Python 3.11** (matching `langgraph.json` and `.venv`)
- **Node.js 18+ & npm** (for the React + Vite frontend)
- **Git**
- *(Optional)* **Firebase CLI** (`npm install -g firebase-tools`) for Firestore Rules/Index deployment or local Firebase Emulators
- *(Optional)* LLM API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`) or local **Ollama** (`http://127.0.0.1:11434`) — **not required** to start the API or run deterministic tests

---

## 4. Environment Configuration

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Configure key settings in `.env`:
   - **Local API Mode:** `APP_MODE=LOCAL` (default; loopback `127.0.0.1:8000`, SQLite at `runtime_data/ringcraft.db`).
   - **Local API Auth Token:** Set `LOCAL_API_TOKEN=<your-secret>` (or leave blank to auto-generate an ephemeral token on startup). Pass it via `X-RingCraft-Token`.
   - **Frontend Firebase Web SDK:** Set `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, and `VITE_FIREBASE_APP_ID`.
   - **Backend Firebase Admin SDK (for `CLOUD` mode or live Firestore):** Set `FIREBASE_ENABLED=true`, `FIREBASE_AUTH_ENABLED=true`, `FIREBASE_FIRESTORE_ENABLED=true`, and `GOOGLE_APPLICATION_CREDENTIALS=<path-outside-repo.json>` (never store service account JSON keys inside the repository).

---

## 5. Running the Backend (FastAPI + SQLite)

### Windows (PowerShell)

1. **Create / activate the Python 3.11 virtual environment and install dependencies:**
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. **Initialize / migrate the SQLite database:**
   ```powershell
   .\.venv\Scripts\python.exe -m alembic upgrade head
   ```

3. **Start the FastAPI backend server (LOCAL mode):**
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   ```

### Linux / macOS

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip && python -m pip install -r requirements.txt
alembic upgrade head
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### Verify Backend Startup
- **Health check:** `http://127.0.0.1:8000/api/v1/health`
- **Readiness check (DB + Alembic revision):** `http://127.0.0.1:8000/api/v1/health/ready`
- **Capabilities discovery:** `http://127.0.0.1:8000/api/v1/capabilities`
- **Interactive OpenAPI (Swagger UI):** `http://127.0.0.1:8000/docs`

### Running in `CLOUD` Mode
```powershell
$env:APP_MODE="CLOUD"
$env:FIREBASE_ENABLED="true"
$env:FIREBASE_PROJECT_ID="<your-firebase-project-id>"
$env:FIREBASE_AUTH_ENABLED="true"
$env:FIREBASE_FIRESTORE_ENABLED="true"
$env:GOOGLE_APPLICATION_CREDENTIALS="<path-to-service-account.json>"
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

---

## 6. Running the Frontend (React + TypeScript + Vite)

1. **Install Node dependencies:**
   ```powershell
   npm install
   ```

2. **Start the Vite development server:**
   ```powershell
   npm run dev
   ```
   The app opens on `http://localhost:5173` (which is pre-allowed in `CORS_ORIGINS`).

3. **Type-check and build for production:**
   ```powershell
   npm run build
   npm run preview
   ```

### Frontend Capabilities
- **Agent Console (`/agents`):** Select or create local profiles, register `PathPolicyGuard`-validated environment bindings, generate `DRAFT` execution plans from natural-language goals (`POST /api/v1/plans/generate`), resolve `clarification_required` prompts against discovered workspace files (`POST /api/v1/plans/clarify`), replan on destination collisions (`POST /api/v1/plans/replan`), and step through Dry-Run → Consent → Exact-Hash Approval → Live Execution → HITL → Verification → Bilingual (English/Hindi) Reports.
- **Controlled Workflows (`/workflows`):** Load persisted profile plans via `ProfilePlanSelector` for dry-run inspection, permission consent, approval, and execution monitoring.

---

## 7. Firebase & Cloud Firestore Setup

- **Security Rules (`firestore.rules`):** Enforces authenticated access (`request.auth != null`), strict per-user ownership on `users/{uid}` and `users/{uid}/library/{entryId}`, private `DRAFT` workflows, public discovery only for `PUBLIC` + `PUBLISHED` workflows, immutable `versions/{versionId}` (`update, delete: if false`), and deny-by-default on all other paths.
- **Composite Indexes (`firestore.indexes.json`):** Indexes `workflows` for owner listing and public category/recency discovery.
- **Deploy Rules & Indexes:**
  ```powershell
  firebase deploy --only firestore
  ```
- **Run Local Firebase Emulators (optional offline cloud testing):**
  ```powershell
  firebase emulators:start --only auth,firestore
  ```

---

## 8. Key API Endpoints

| Area | Endpoints | Auth |
| :--- | :--- | :--- |
| **System** | `GET /api/v1/health`, `/health/ready`, `/health/providers`, `/version`, `/capabilities` | Public |
| **Local Profiles & Bindings** | `GET/POST /api/v1/profiles`, `GET /profiles/{id}/plans`, `GET/POST /profiles/{id}/bindings` | `X-RingCraft-Token` |
| **Sandbox** | `POST /api/v1/sandbox/generate` | `X-RingCraft-Token` |
| **Planning & Consent** | `POST /api/v1/plans/generate`, `/plans/clarify`, `/plans/replan`, `/plans/dry-run`, `/plans/consent`, `/plans/approve` | `X-RingCraft-Token` |
| **Execution & HITL** | `POST /api/v1/runs`, `GET /runs/{id}`, `GET /runs/{id}/approvals`, `POST /runs/{id}/approvals/{aid}`, `POST /runs/{id}/cancel`, `POST /runs/{id}/rollback` | `X-RingCraft-Token` |
| **Audit & Reports** | `GET /api/v1/runs/{id}/logs`, `GET /runs/{id}/artifacts`, `POST /runs/{id}/verify`, `GET /runs/{id}/report` | `X-RingCraft-Token` |
| **Packages (`.ringflow`)** | `POST /api/v1/packages/export`, `/packages/import`, `/packages/install` | `X-RingCraft-Token` |
| **Cloud Sharing** | `POST /api/v1/auth/bootstrap`, `GET/PATCH /auth/me*`, `POST/GET /cloud/workflows*`, `POST /cloud/workflows/{id}/publish`, `GET /cloud/discover*`, `POST /cloud/discover/{id}/versions/{vid}/import`, `GET /cloud/library` | Firebase Bearer ID Token |

Full OpenAPI schemas are exported at `docs/api/openapi.v1.json` (LOCAL) and `docs/api/openapi.cloud.v1.json` (CLOUD).

---

## 9. Running Tests

Run the integration test suite (covering profiles, environment bindings, plan generation, clarification, replanning, dry-run, consent, approval, controlled execution, HITL, verification, `.ringflow` packages, and cloud sharing):

```powershell
$env:DEBUG="false"
python -m pytest tests/integration -q
```

**Integration Suite:** `38 passed` (verified with `DEBUG=false`).

Run the frontend TypeScript check and Vite production build:

```powershell
npm run build
```

*(Note: On Windows PowerShell, if your shell has `DEBUG=WARN` set globally, set `$env:DEBUG="false"` before running `uvicorn` or `pytest` so Pydantic `Settings.DEBUG` parses cleanly.)*

Full deterministic backend test suite (when `.venv` with all dependencies is configured):

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_workflow_v1.py tests/integration tests/unit_tests/test_app_config.py tests/unit_tests/test_database.py tests/unit_tests/test_api_security.py tests/unit_tests/test_api_errors.py tests/unit_tests/test_tools_pytest.py tests/unit_tests/test_migrations.py tests/unit_tests/test_domain_state_machines.py tests/unit_tests/test_domain_contracts_and_hashing.py tests/unit_tests/test_repositories_and_transactions.py tests/unit_tests/test_firebase_config_and_security.py tests/unit_tests/test_firebase_auth_and_cloud_isolation.py tests/unit_tests/test_migration_firebase_uid.py tests/unit_tests/test_path_policy.py tests/unit_tests/test_windows_path_security.py tests/unit_tests/test_sensitive_resource_and_recursive.py tests/unit_tests/test_permission_plan_approval_and_engine.py tests/unit_tests/test_guarded_tools.py tests/unit_tests/test_scanner_intelligence.py tests/unit_tests/test_dynamic_planner.py tests/unit_tests/test_adaptive_personalisation.py -q
```

---

## 10. Key Documentation

- [project.md](project.md) — Consolidated phase status, limitations, and test baseline
- [docs/API_CONTRACTS.md](docs/API_CONTRACTS.md) — Endpoint reference and auth boundaries
- [docs/SECURITY_THREAT_MODEL.md](docs/SECURITY_THREAT_MODEL.md) — Threat model and trust boundaries
- [docs/DATABASE_ARCHITECTURE.md](docs/DATABASE_ARCHITECTURE.md) — 15-table SQLite schema & state machines
- [docs/FIREBASE_ARCHITECTURE.md](docs/FIREBASE_ARCHITECTURE.md) — Hybrid Firebase Auth & Firestore design
- [docs/LOCAL_BACKEND_SETUP.md](docs/LOCAL_BACKEND_SETUP.md) — Detailed local backend setup guide
