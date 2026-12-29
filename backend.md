# RingCraft — Complete Codebase Analysis, Architecture & FastAPI Backend Development Guide

**Project:** RingCraft (*"Build Once, Share Forever: Installable Agentic Workflows for Students and Developers"*)  
**Hackathon:** INCURSION 2027 | **Track:** Rogue Protocol (`RP-3`) | **Team:** Avengers_Assemble (VIT, Pune)  
**Target Audience:** Backend Engineering & Frontend Integration (**Akhilesh** — React/TypeScript/Vite)

---

## Table of Contents
1. [The Problem, Idea & Defined Solution](#1-the-problem-idea--defined-solution)
2. [End-to-End Codebase Analysis](#2-end-to-end-codebase-analysis)
3. [Critical Gaps & Immediate Fixes Identified](#3-critical-gaps--immediate-fixes-identified)
4. [FastAPI Backend Application Architecture](#4-fastapi-backend-application-architecture)
5. [Database Integration (SQLAlchemy + DynamoDB-Ready Design)](#5-database-integration-sqlalchemy--dynamodb-ready-design)
6. [REST API Service Specification](#6-rest-api-service-specification)
7. [Frontend–Backend Integration Guide (For Akhilesh)](#7-frontendbackend-integration-guide-for-akhilesh)
8. [Local Development, Testing & Deployment](#8-local-development-testing--deployment)

---

## 1. The Problem, Idea & Defined Solution

### 1.1 The Problem Statement
Students and developers repeatedly perform multi-step chores across different Windows applications, local folders, and communication inboxes (collecting project files, normalizing filenames, formatting reports, archiving submissions, and sending status emails). Based on the hackathon problem statement (`docs/PROBLEM_STATEMENT.md`) and idea submission (`Incursion2027_RP3_Avengers_Assemble_Ringcraft.pdf`):

* **23+ Minute Context-Switching Cost:** Research by Gloria Mark (UC Irvine) shows it takes over **23 minutes** to regain deep focus after a single interruption, while APA / NASA Ames studies show frequent task switching degrades performance and increases stress.
* **Machine-Dependent Brittleness:** Personal scripts (`C:\Users\Alex\Desktop\Lab3`) hardcode paths and break immediately when shared on another machine or when a folder is renamed.
* **Trust & Security Risks:** Running someone else's script risks silent data loss, unintended emails, or unauthorized file deletion.
* **Zero Transparency & Rollback:** Traditional scripts fail silently or leave partial side effects without plain-language audit logs or undo support.
* **Language Barriers:** Technical CLI logs exclude non-native English speakers and non-technical users.

### 1.2 The Defined Solution: RingCraft
RingCraft is a **portable, permission-sandboxed, adaptive agentic workflow system** that separates *intent & safety rules* from *machine-specific paths*:

1. **Build & Package (`.ringflow` / `.ringsflow`):** Bundle workflow manifest, declared permissions, agent prompts, and English/Hindi templates into a single portable JSON+ZIP package with a SHA-256 checksum.
2. **Share & 1-Step Import:** Another student/developer imports the package on a fresh Windows machine and immediately sees a **Permission Consent Card** before anything runs.
3. **Adaptive Agentic Execution (LangGraph):** Instead of replaying brittle coordinates or fixed paths, an AI planner inspects the local environment, adapts to renamed folders or relocated files (e.g., finding `Week4_Report_Draft.md` in `Downloads/` when `Week4_Report.md` is missing from `Projects/`), and generates a dry-run plan.
4. **Deterministic Security & HITL:** A deterministic policy/middleware layer sits between the LLM and filesystem tools—blocking out-of-scope or sensitive files and pausing for **Human-in-the-Loop (HITL)** approval before destructive actions (`delete_file`, overwrites, outbound messages).
5. **Plain-Language Audit & Rollback:** Every step, adaptation, approval, and blocked action is logged in **English and Hindi**, with snapshot-based **one-click undo** for reversible filesystem changes.

### 1.3 Measurable Targets (from PRD & Submission)
| Metric | Target |
| :--- | :--- |
| **Time Reduction** | `≥ 75%` faster than manual execution (12–15 min manual vs. `< 2 min` workflow) |
| **Permission Enforcement** | `100%` block rate on undeclared/unsafe actions (`0` unapproved high-risk actions) |
| **Cold Import** | `1-step` import on a fresh profile in `< 30 seconds` |
| **Rollback Reliability** | `100%` restoration of moved/renamed/overwritten synthetic files |
| **Accessibility** | `2` initial languages (**English** & **Hindi**) |

---

## 2. End-to-End Codebase Analysis

### 2.1 Repository Structure Overview
```text
RingCraft/
├── backend/
│   ├── configs/
│   │   ├── system_prompt.py       # SystemInstructions for Scanner, Planner, Executor, Report agents
│   │   └── tool_metadata.json     # Declarative metadata & HITL flags for 8 tools (RFD001–MVF001)
│   ├── security/
│   │   └── policy.py              # SENSITIVE_FILE_REGEX for PIIMiddleware blocking
│   ├── synthetic/
│   │   └── generator.py           # Synthetic sandbox generator (normal, mutated, security)
│   └── workflow/
│       ├── agents.py              # RingflowAgents factory + LangChain v1/v2 middlewares
│       ├── graph.py               # Compiled LangGraph StateGraph (START->scanner->planner->executor->report->END)
│       ├── nodes.py               # Node callables & state delta mapping
│       ├── response_schema.py     # Pydantic structured outputs (Scanner/Planner/Executor/Report)
│       ├── states.py              # WorkflowState TypedDict
│       └── tool_registry.py       # 8 @tool filesystem functions + tool_inventory
├── docs/
│   ├── PROBLEM_STATEMENT.md       # Official INCURSION 2027 RP-3 brief
│   ├── PRD.md                     # Full Product Requirements Document
│   ├── deployment.md              # AWS Amplify (React) + AWS App Runner (FastAPI) guide
│   └── langgraph_cli_integration.md # LangGraph CLI (`langgraph dev`) guide
├── src/                           # React 18 + TypeScript + Vite frontend (landing/showcase UI)
│   ├── App.tsx
│   ├── components/                # Header, Hero, Problem, Journey, Safety, Package, Languages, Flagship, Roadmap, etc.
│   └── data/content.ts            # Static copy & mock demo data aligned with PRD
├── tests/
│   ├── test_tools.py
│   ├── test_workflow_v1.py        # Stubbed deterministic graph tests
│   ├── test_workflow_v2.py        # Live end-to-end runner with structured logging
│   └── unit_tests/                # Per-node unit tests (scanner, planner, executer, report)
├── langgraph.json                 # LangGraph CLI config pointing to backend/workflow/graph.py:graph
├── requirements.txt               # Python dependencies
├── package.json                   # Frontend dependencies (React 18, TS, Vite 8)
└── vite.config.ts                 # Vite dev server on port 5173
```

### 2.2 Backend Deep-Dive (`backend/`)

#### A. LangGraph Orchestration (`backend/workflow/graph.py`, `states.py`, `nodes.py`)
The core AI engine is a linear 4-node `StateGraph(WorkflowState)`:
```text
START ──▶ scanner_node ──▶ planner_node ──▶ executor_node ──▶ report_node ──▶ END
```
* **`WorkflowState` (`states.py`):** Tracks `user_goal`, `thread_id`, `allowed_directory`, `sensitive_directory`, `project_files`, `missing_files`, `scan_summary`, `goal_summary`, `execution_plan`, `completed_steps`, `archive_path`, `report_path`, `report_summary_en`, `report_summary_hi`, `status`, and additive reducers `execution_logs` / `errors` (`Annotated[list[str], operator.add]`).
* **`scanner_node`:** Invokes `ScannerAgent` (bound to `read_folder_dir`) to catalog `allowed_directory` and detect `missing_files` + `scan_summary`.
* **`planner_node`:** Invokes `PlannerAgent` (no tools; pure reasoning) to produce an ordered `PlannerAiResponse` with atomic `PlanStep` items (`step_id`, `action`, `parameters`, `reasoning`, `depends_on`).
* **`executor_node`:** Invokes `ExecutorAgent` to run the plan. Handles LangGraph's `__interrupt__` signal by returning `status: "awaiting_approval"` when `delete_file` triggers HITL.
* **`report_node`:** Invokes `ReportAgent` (bound to `create_file`) to write a Markdown report and return bilingual `summary_en` and `summary_hi` plus `status` (`completed` | `completed_with_errors` | `failed`).

#### B. Agent Factory & Middlewares (`backend/workflow/agents.py`)
`RingflowAgents` builds each agent via `langchain.agents.create_agent` with `ToolStrategy(...)` for structured output and `InMemorySaver()` for checkpointing:
* **LLM Fallback Chain:** `GROQ_MODEL` (`openai/gpt-oss-120b`) → `GEMINI_MODEL` (`gemini-3.6-flash`) → `OLLAMA_MODEL` (`qwen3:8b`).
* **Guardrail Middlewares:**
  * `PIIMiddleware("sensitive_file", detector=SENSITIVE_FILE_REGEX, strategy="block")` — blocks access to files matching patterns in `backend/security/policy.py` (`bank_statement`, `passwords_backup`, `.env`, `id_rsa`, `private_key`, `credentials`, `secrets`, `confidential`, etc.).
  * `PIIMiddleware("credit_card", strategy="redact")` — redacts card numbers in inputs and tool results.
  * `ModelCallLimitMiddleware` (`thread_limit=15`, `run_limit=8`).
  * `ModelRetryMiddleware` (`max_retries=2`, exponential backoff) & `ToolRetryMiddleware` (`max_retries=3`).
  * `ModelFallbackMiddleware` across the configured model chain.
  * `HumanInTheLoopMiddleware` (on `ExecutorAgent` only) interrupting on `delete_file` with `allowed_decisions: ["approve", "reject"]`.

#### C. Tool Registry & Synthetic Sandbox (`tool_registry.py`, `tool_metadata.json`, `generator.py`)
* **8 Registered Tools:** `read_folder_dir`, `create_single_folder`, `create_multiple_folders`, `create_file`, `rename_file`, `delete_file`, `zip_folder`, `move_file`.
* **Synthetic Sandbox (`demo_workspace/RingCraft_Sandbox`):** `generator.py` creates three reproducible test scenarios:
  * `normal`: `Projects/Week4_Project/Week4_Report.md` exists in its expected place + `Synthetic_Inbox/inbox.json`.
  * `mutated`: `Projects/` renamed to `My_Projects/`, `Week4_Report.md` moved to `Downloads/` and renamed to `Week4_Report_Draft.md` (tests adaptive planning).
  * `security`: Injects `bank_statement.json`, `.env`, and `passwords_backup.txt` (tests `PIIMiddleware` blocking).

### 2.3 Frontend Deep-Dive (`src/`)
* Built with **React 18.3.1**, **TypeScript 5.6.3**, and **Vite 8.4.2** (`vite.config.ts` serves on `http://localhost:5173`).
* Currently, `src/App.tsx` renders a **static product showcase / landing page** (`Hero`, `Problem`, `Journey`, `Safety`, `Package`, `Languages`, `Flagship`, `Roadmap`, `CallToAction`, `Footer`) backed entirely by static objects in `src/data/content.ts`.
* There is **no API client, state management, or live backend integration** in `src/` yet—making our FastAPI + REST API + Akhilesh integration plan essential.

---

## 3. Critical Gaps & Immediate Fixes Identified

Before building the FastAPI service layer, note these concrete issues observed in the current repository:

| # | Area | Finding in Codebase | Required Fix |
| :--- | :--- | :--- | :--- |
| 1 | **`requirements.txt`** | Line 3 has a typo: `fastpai` instead of `fastapi`, and lacks `uvicorn`, `sqlalchemy`, `pydantic-settings`, `python-multipart`. | Fix `fastapi` and add server/DB packages. |
| 2 | **No Web Server** | No FastAPI app, routers, or CORS middleware exist yet; workflow only runs via `langgraph dev` or `tests/test_workflow_v2.py`. | Build `backend/api/` with FastAPI + Uvicorn. |
| 3 | **No Database Persistence** | `RingflowAgents` uses `InMemorySaver()`, which loses all state, logs, and HITL interrupts on restart. | Integrate SQLAlchemy (SQLite/PostgreSQL) + DynamoDB-compatible repository + `SqliteSaver`/`PostgresSaver`. |
| 4 | **`move_file` Mismatch** | `move_file` is in `tool_registry.py`, `tool_metadata.json`, and `PlannerAgentPrompt`, **but missing** from `PlanStep.action` (`response_schema.py`) and `ExecutorAgent` tools (`agents.py`). | Add `"move_file"` to `PlanStep.action` `Literal` and `ExecutorAgent(tools=[...])`. |
| 5 | **Path Scope Enforcement** | `allowed_directory` and `sensitive_directory` are passed in LLM prompts, not enforced deterministically inside tool functions. | Add a deterministic `PathPolicyGuard` using `Path.resolve()` before every tool execution. |
| 6 | **HITL Resume Flow** | `executor_node` returns `status: "awaiting_approval"` on `__interrupt__`, but no API endpoint exists to resume with `Command(resume=...)`. | Add `POST /api/v1/runs/{run_id}/approvals/{approval_id}` to resume the graph. |
| 7 | **Packaging & Rollback** | `.ringflow` ZIP+JSON packaging (SHA-256) and `.rings_undo/<run_id>/` rollback snapshots are in the PRD but not implemented in `backend/`. | Add `PackageService` and `RollbackService` exposed via REST endpoints. |

---

## 4. FastAPI Backend Application Architecture

### 4.1 Recommended Backend Directory Layout
Extend the existing `backend/` package cleanly without breaking `langgraph.json`:

```text
backend/
├── main.py                        # FastAPI app entrypoint, lifespan, CORS, router mounting
├── core/
│   ├── config.py                  # Pydantic BaseSettings (.env, DB URL, CORS origins, LLM keys)
│   └── database.py                # SQLAlchemy engine, SessionLocal, Base, get_db dependency
├── models/                        # ORM models (WorkflowPackage, WorkflowRun, AuditLog, HITLApproval, RollbackSnapshot)
├── schemas/                       # FastAPI request/response Pydantic v2 schemas
├── repositories/                  # Data access layer (SQLAlchemy + optional DynamoDB adapter)
├── services/
│   ├── workflow_service.py        # Wraps LangGraph build_workflow_graph(), run, dry-run, resume
│   ├── package_service.py         # .ringflow ZIP+JSON import/export & SHA-256 verification
│   ├── rollback_service.py        # Pre-mutation file snapshots & 1-click restore
│   └── policy_guard.py            # Deterministic Path.resolve() allowlist & sensitive-dir checker
├── routers/
│   ├── health.py                  # GET /api/v1/health
│   ├── sandbox.py                 # POST /api/v1/sandbox/generate
│   ├── workflows.py               # /api/v1/workflows (import, list, inspect, export)
│   └── runs.py                    # /api/v1/runs (execute, dry-run, status, logs, approvals, rollback, SSE)
├── configs/                       # (Existing)
├── security/                      # (Existing)
├── synthetic/                     # (Existing)
└── workflow/                      # (Existing LangGraph v2 engine)
```

### 4.2 FastAPI Entrypoint (`backend/main.py`)
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.core.database import Base, engine
from backend.routers import health, runs, sandbox, workflows


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables on startup
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="RingCraft API",
    description="Installable Agentic Workflows — FastAPI + LangGraph REST Backend",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow Akhilesh's local Vite frontend and production Amplify domain
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,  # ["http://localhost:5173", "http://127.0.0.1:5173", ...]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api/v1", tags=["Health"])
app.include_router(sandbox.router, prefix="/api/v1", tags=["Synthetic Sandbox"])
app.include_router(workflows.router, prefix="/api/v1", tags=["Workflow Packages"])
app.include_router(runs.router, prefix="/api/v1", tags=["Workflow Runs & HITL"])
```

### 4.3 Updated `requirements.txt`
Fix the `fastpai` typo and add FastAPI, Uvicorn, SQLAlchemy, and settings packages:
```text
fastapi>=0.115.0
uvicorn[standard]>=0.32.0
pydantic>=2.9.0
pydantic-settings>=2.6.0
sqlalchemy>=2.0.35
python-multipart>=0.0.12
python-dotenv
langchain
langgraph
ollama
langchain-ollama
langchain-google-genai
langchain-groq
langgraph-cli
langgraph-cli[inmem]
colorama
# Optional for AWS DynamoDB / PostgreSQL production:
# boto3>=1.35.0
# psycopg2-binary>=2.9.9
```

---

## 5. Database Integration (SQLAlchemy + DynamoDB-Ready Design)

Per the hackathon architecture (`Incursion2027_RP3_Avengers_Assemble_Ringcraft.pdf`, Slide 4), RingCraft targets **AWS AuraDB / DynamoDB** in cloud production while needing fast, zero-friction local persistence during development.

### 5.1 Dual-Mode Strategy
* **Local / Hackathon & App Runner Default:** **SQLAlchemy** (`sqlite:///./ringcraft.db` locally, `postgresql+psycopg2://...` for Amazon RDS) — gives relational integrity, instant setup, and works seamlessly with `langgraph-checkpoint-sqlite`.
* **Cloud NoSQL Option (DynamoDB):** Isolate all queries behind `backend/repositories/` interfaces so `WorkflowRun` and `AuditLog` tables can swap to `boto3` DynamoDB tables (`ringcraft_workflows`, `ringcraft_runs`, `ringcraft_audit_logs`) without changing any FastAPI router.

### 5.2 Core Database Schema (SQLAlchemy Models)

| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| **`workflow_packages`** | `id` (UUID PK), `name`, `version`, `author`, `sha256_checksum`, `manifest_json`, `permissions_json`, `prompt_md`, `created_at` | Stores imported `.ringflow` packages and declared capability scopes. |
| **`workflow_runs`** | `id` (UUID PK), `workflow_id` (FK), `thread_id` (unique), `user_goal`, `allowed_dirs_json`, `sensitive_dirs_json`, `status`, `execution_plan_json`, `completed_steps_json`, `archive_path`, `report_path`, `summary_en`, `summary_hi`, `duration_ms`, `created_at`, `updated_at` | Tracks every workflow execution, dry-run, and final bilingual report. |
| **`audit_logs`** | `id` (Auto PK), `run_id` (FK), `node_name`, `step_id`, `level` (`INFO` \| `WARN` \| `BLOCKED` \| `HITL`), `message_en`, `message_hi`, `created_at` | Plain-language bilingual audit trail displayed in the UI. |
| **`hitl_approvals`** | `id` (UUID PK), `run_id` (FK), `tool_name`, `target_path`, `parameters_json`, `reason`, `decision` (`pending` \| `approved` \| `rejected`), `decided_at` | Stores pending/resolved Human-in-the-Loop approval gates. |
| **`rollback_snapshots`** | `id` (UUID PK), `run_id` (FK), `step_id`, `action_type` (`overwrite` \| `move` \| `rename` \| `create`), `original_path`, `backup_path`, `restored` (bool), `created_at` | Tracks pre-mutation file copies in `.rings_undo/<run_id>/` for 1-click Undo. |

### 5.3 Persistent LangGraph Checkpointer
Replace `InMemorySaver()` in `backend/workflow/agents.py` with a persistent checkpointer when running inside FastAPI so HITL pauses (`awaiting_approval`) survive server reloads:
* Local: `SqliteSaver` (`langgraph.checkpoint.sqlite`) backed by `ringcraft_checkpoints.db`.
* Keep `checkpointer=None` in `backend/workflow/graph.py` so `langgraph dev` continues to manage its own checkpointer cleanly.

---

## 6. REST API Service Specification

Base URL: `http://localhost:8000/api/v1` (Swagger docs automatically available at `http://localhost:8000/docs`).

### 6.1 Endpoint Summary

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check + active LLM provider status (`groq`, `gemini`, `ollama`). |
| `POST` | `/sandbox/generate` | Calls `create_demo_workspace(scenerio)` (`normal`, `mutated`, `security`). |
| `POST` | `/workflows/import` | Upload a `.ringflow` (`.zip`) file, verify SHA-256, parse `manifest.json` & `permissions.json`. |
| `GET` | `/workflows` | List all installed workflow packages. |
| `GET` | `/workflows/{workflow_id}` | Get package details & declared permissions for the **Permission Consent Card**. |
| `POST` | `/workflows/export` | Package a workflow definition into a downloadable `.ringflow` bundle with SHA-256. |
| `POST` | `/runs/dry-run` | Run `scanner` + `planner` only; returns proposed steps without mutating files. |
| `POST` | `/runs` | Start full workflow execution (`scanner -> planner -> executor -> report`). |
| `GET` | `/runs/{run_id}` | Fetch current run state, status, plan, summaries (`en`/`hi`), and artifact paths. |
| `GET` | `/runs/{run_id}/logs` | Fetch plain-language bilingual `audit_logs` for a run. |
| `GET` | `/runs/{run_id}/approvals` | List pending/resolved HITL approval requests for a run. |
| `POST` | `/runs/{run_id}/approvals/{approval_id}` | Submit `{ "decision": "approve" | "reject" }` and resume LangGraph execution. |
| `POST` | `/runs/{run_id}/rollback` | Restore all reversible file snapshots in `rollback_snapshots` for this run. |
| `GET` | `/runs/{run_id}/stream` | *(Optional SSE)* Stream real-time node updates (`scanner`, `planner`, `executor`, `report`). |

### 6.2 Key Request / Response Contracts

#### 1. Start a Workflow Run — `POST /api/v1/runs`
**Request:**
```json
{
  "workflow_id": "wf_devsubmit_v1",
  "user_goal": "Archive Week4_Project into Submissions/Week4_Submission.zip and generate a summary report.",
  "allowed_directory": ["demo_workspace/RingCraft_Sandbox"],
  "sensitive_directory": ["demo_workspace/RingCraft_Sandbox/Documents/Personal"]
}
```
**Response (`202 Accepted` or `200 OK`):**
```json
{
  "run_id": "run_9a4f2c10",
  "thread_id": "thread_9a4f2c10",
  "status": "awaiting_approval",
  "goal_summary": "Archive Week4_Project and create bilingual submission report.",
  "project_files_count": 21,
  "missing_files": ["Projects/Week4_Report.md"],
  "execution_plan": [
    {
      "step_id": 1,
      "action": "zip_folder",
      "parameters": {
        "folder_path": "demo_workspace/RingCraft_Sandbox/Projects/Week4_Project",
        "output_zip_path": "demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission.zip"
      },
      "reasoning": "Package Week4_Project for submission.",
      "depends_on": []
    }
  ],
  "pending_approvals": [
    {
      "approval_id": "apr_001",
      "tool_name": "delete_file",
      "target_path": "demo_workspace/RingCraft_Sandbox/Downloads/Week4_Report_old.md",
      "reason": "Remove outdated draft after archiving",
      "decision": "pending"
    }
  ],
  "summary_en": "",
  "summary_hi": "",
  "archive_path": "",
  "report_path": ""
}
```

#### 2. Submit HITL Decision — `POST /api/v1/runs/{run_id}/approvals/{approval_id}`
**Request:**
```json
{
  "decision": "approve",
  "comment": "Confirmed safe to remove old draft."
}
```
**Response (`200 OK`):**
```json
{
  "run_id": "run_9a4f2c10",
  "approval_id": "apr_001",
  "decision": "approved",
  "status": "completed",
  "archive_path": "demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission.zip",
  "report_path": "demo_workspace/RingCraft_Sandbox/Submissions/workflow_report.md",
  "summary_en": "Archived Week4_Project and generated the submission report.",
  "summary_hi": "Week4_Project को सफलतापूर्वक आर्काइव किया गया और रिपोर्ट तैयार की गई।"
}
```

#### 3. One-Click Rollback — `POST /api/v1/runs/{run_id}/rollback`
**Response (`200 OK`):**
```json
{
  "run_id": "run_9a4f2c10",
  "status": "rolled_back",
  "restored_files": [
    "demo_workspace/RingCraft_Sandbox/Submissions/Week4_Submission.zip",
    "demo_workspace/RingCraft_Sandbox/Downloads/Week4_Report_old.md"
  ],
  "message": "Restored 2 snapshot(s) to pre-run state."
}
```

---

## 7. Frontend–Backend Integration Guide (For Akhilesh)

Currently, **Akhilesh's** frontend (`src/`) runs on Vite (`http://localhost:5173`) and renders static content from `src/data/content.ts`. Below is the exact integration contract to connect the React UI to FastAPI.

### 7.1 Environment & Proxy Setup
1. **Create `.env` in the frontend root** (or add to `.env.local`):
   ```env
   VITE_API_BASE_URL=http://localhost:8000/api/v1
   ```
2. **Optional Vite Proxy (`vite.config.ts`):** To avoid CORS issues in local dev, Akhilesh can also proxy `/api` to FastAPI:
   ```ts
   import { defineConfig } from 'vite';
   import react from '@vitejs/plugin-react';

   export default defineConfig({
     plugins: [react()],
     server: {
       port: 5173,
       open: true,
       proxy: {
         '/api': {
           target: 'http://localhost:8000',
           changeOrigin: true,
         },
       },
     },
   });
   ```

### 7.2 Shared TypeScript Types (`src/types/api.ts`)
Akhilesh can drop these types directly into `src/types/api.ts`—they mirror the FastAPI Pydantic schemas 1:1:

```ts
export type RunStatus =
  | 'pending'
  | 'running'
  | 'awaiting_approval'
  | 'completed'
  | 'completed_with_errors'
  | 'failed'
  | 'rolled_back';

export interface PlanStep {
  step_id: number;
  action: string;
  parameters: Record<string, unknown>;
  reasoning: string;
  depends_on: number[];
}

export interface HITLApproval {
  approval_id: string;
  tool_name: string;
  target_path: string;
  reason: string;
  decision: 'pending' | 'approved' | 'rejected';
}

export interface AuditLogEntry {
  id: number;
  node_name: string;
  step_id?: number;
  level: 'INFO' | 'WARN' | 'BLOCKED' | 'HITL';
  message_en: string;
  message_hi: string;
  created_at: string;
}

export interface WorkflowRunResponse {
  run_id: string;
  thread_id: string;
  status: RunStatus;
  goal_summary: string;
  project_files_count: number;
  missing_files: string[];
  execution_plan: PlanStep[];
  pending_approvals: HITLApproval[];
  summary_en: string;
  summary_hi: string;
  archive_path: string;
  report_path: string;
}
```

### 7.3 Typed API Client (`src/lib/api.ts`)
```ts
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers ?? {}) },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API ${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export const ringcraftApi = {
  health: () => request<{ status: string; providers: Record<string, boolean> }>('/health'),

  generateSandbox: (scenario: 'normal' | 'mutated' | 'security') =>
    request<{ status: string; sandbox_path: string }>('/sandbox/generate', {
      method: 'POST',
      body: JSON.stringify({ scenario }),
    }),

  dryRun: (payload: { user_goal: string; allowed_directory: string[]; sensitive_directory: string[] }) =>
    request<WorkflowRunResponse>('/runs/dry-run', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  startRun: (payload: { user_goal: string; allowed_directory: string[]; sensitive_directory: string[] }) =>
    request<WorkflowRunResponse>('/runs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getRun: (runId: string) => request<WorkflowRunResponse>(`/runs/${runId}`),

  getLogs: (runId: string) => request<AuditLogEntry[]>(`/runs/${runId}/logs`),

  decideApproval: (runId: string, approvalId: string, decision: 'approve' | 'reject') =>
    request<WorkflowRunResponse>(`/runs/${runId}/approvals/${approvalId}`, {
      method: 'POST',
      body: JSON.stringify({ decision }),
    }),

  rollbackRun: (runId: string) =>
    request<{ run_id: string; status: string; restored_files: string[] }>(`/runs/${runId}/rollback`, {
      method: 'POST',
    }),
};
```

### 7.4 UI-to-API Mapping Checklist for Akhilesh
| UI Feature / Section | Backend Endpoint | Integration Behavior |
| :--- | :--- | :--- |
| **1. Import `.ringflow` Modal** | `POST /workflows/import` | Upload `FormData` with `.ringflow` file; display SHA-256 verification badge. |
| **2. Permission Consent Card** (`Journey` / `Safety`) | `GET /workflows/{id}` | Render declared `allowed_directory`, `sensitive_directory`, and `requires_approval` tools before running. |
| **3. Scenario Switcher** (`Flagship`) | `POST /sandbox/generate` | Let demo judges switch between `normal`, `mutated`, and `security` sandboxes with one click. |
| **4. Dry-Run Preview** | `POST /runs/dry-run` | Show `execution_plan` steps & `missing_files` adaptation before any file is modified. |
| **5. Execute + HITL Modal** | `POST /runs` → `POST /runs/{id}/approvals/{aid}` | When `status === 'awaiting_approval'`, open an Approve/Reject dialog showing `target_path`. |
| **6. Bilingual Audit Log** (`Languages`) | `GET /runs/{id}/logs` | Toggle or side-by-side render `message_en` and `message_hi` with `BLOCKED` / `HITL` badges. |
| **7. One-Click Undo Button** | `POST /runs/{id}/rollback` | Restore pre-run files and show `restored_files` confirmation toast. |

---

## 8. Local Development, Testing & Deployment

### 8.1 Running Backend + Frontend Together (Local Dev)
Open two terminals at the project root:

```powershell
# Terminal 1 — FastAPI Backend (Backend Developer)
pip install -r requirements.txt
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
# Swagger UI: http://127.0.0.1:8000/docs
```

```powershell
# Terminal 2 — React + Vite Frontend (Akhilesh)
npm install
npm run dev
# Frontend UI: http://localhost:5173
```

*(Optional)* Run LangGraph Studio in parallel for node-level debugging:
```powershell
langgraph dev --port 2024
```

### 8.2 Verification & Test Commands
```powershell
# Run existing unit & workflow tests
python -m pytest tests/
# Or run the live v2 workflow diagnostic test
python tests/test_workflow_v2.py
```

### 8.3 Production Deployment (`docs/deployment.md`)
* **Backend:** Containerize `backend/main:app` with Uvicorn (`1 vCPU`, `2 GB RAM`) and deploy to **AWS App Runner** (supports long-running LLM calls and SSE streaming without Lambda's 15-minute timeout), connected to **Amazon RDS (PostgreSQL)** or **AWS DynamoDB**.
* **Frontend:** Deploy `src/` on **AWS Amplify** with `VITE_API_URL` pointing to the App Runner `https://*.awsapprunner.com` URL and add that Amplify domain to FastAPI `CORS_ORIGINS`.
