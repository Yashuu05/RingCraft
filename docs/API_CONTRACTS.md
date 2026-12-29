# RingCraft — Initial API Contracts (Phase 02)

**Audience:** Frontend Engineering (**Akhilesh** — React + TypeScript + Vite)  
**OpenAPI Artifact:** [openapi.v1.json](./api/openapi.v1.json)  
**Status:** Phase 02 Foundation (`workflow_execution` is disabled; `rings_integration` is blocked)

---

## 1. Connection & Security Basics

- **API Base URL:** `http://127.0.0.1:8000/api/v1` (Swagger UI: `http://127.0.0.1:8000/docs`)
- **Allowed Development CORS Origins:** `http://localhost:5173`, `http://127.0.0.1:5173`
- **Local API Authentication (State-Changing Endpoints):**
  - Send header `X-RingCraft-Token: <token>` (or `Authorization: Bearer <token>`).
  - Never hardcode `LOCAL_API_TOKEN` in `src/` or `VITE_*` build variables; pass it via session/runtime input during local testing.
- **Request ID Correlation:** Every response includes `X-Request-ID`. Pass `X-Request-ID` on requests if you want end-to-end trace correlation.

---

## 2. Standard Error Contract

All `4xx` / `5xx` responses return:
```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Local API authentication token is required.",
    "request_id": "00add122ed55449fbc7f4c64fa9d1284"
  }
}
```
Common codes: `VALIDATION_ERROR` (`422`), `UNAUTHORIZED` (`401`), `INVALID_TOKEN` (`401`), `UNTRUSTED_ORIGIN` (`403`), `SANDBOX_LIMIT_REACHED` (`429`), `DATABASE_ERROR` (`503`), `INTERNAL_SERVER_ERROR` (`500`).

---

## 3. Implemented Endpoints (Phase 02)

| Method | Route | Auth | Status Codes | Purpose |
| :--- | :--- | :---: | :--- | :--- |
| `GET` | `/api/v1/health` | No | `200` | Basic liveness check |
| `GET` | `/api/v1/health/ready` | No | `200`, `503` | Database, config & storage readiness |
| `GET` | `/api/v1/health/providers` | No | `200` | Safe LLM provider config & dependency status |
| `GET` | `/api/v1/version` | No | `200` | Service version & `rings_enabled` flag |
| `GET` | `/api/v1/capabilities` | No | `200` | Implemented feature flags for UI gating |
| `POST` | `/api/v1/sandbox/generate` | **Yes** | `201`, `401`, `403`, `422`, `429` | Create isolated synthetic workspace |
| `POST` | `/api/v1/plans/dry-run` | **Yes** | `200`, `401`, `404`, `409`, `422` | Preview execution plan without mutations |
| `POST` | `/api/v1/plans/consent` | **Yes** | `200`, `401`, `403`, `404`, `409` | Record explicit permission grant/denial |
| `POST` | `/api/v1/plans/approve` | **Yes** | `200`, `401`, `404`, `409` | Approve exact previewed execution plan |
| `POST` | `/api/v1/runs` | **Yes** | `201`, `401`, `404`, `409`, `422` | Start controlled execution of an approved plan (idempotent) |
| `GET` | `/api/v1/runs/{run_id}` | **Yes** | `200`, `401`, `404` | Retrieve workflow run status, steps, and pending approvals |
| `GET` | `/api/v1/runs/{run_id}/approvals` | **Yes** | `200`, `401`, `404` | List pending HITL approval requests for a run |
| `POST` | `/api/v1/runs/{run_id}/approvals/{approval_id}` | **Yes** | `200`, `401`, `404`, `409` | Approve or reject a paused HITL action and resume or block |
| `POST` | `/api/v1/runs/{run_id}/cancel` | **Yes** | `200`, `401`, `404`, `409` | Cancel a pending, running, or waiting-approval run |
| `POST` | `/api/v1/runs/{run_id}/rollback` | **Yes** | `200`, `401`, `404`, `409` | Roll back executed mutations in reverse order |
| `GET` | `/api/v1/runs/{run_id}/logs` | **Yes** | `200`, `401`, `404` | Retrieve sanitised append-only audit log events for a run |
| `GET` | `/api/v1/runs/{run_id}/artifacts` | **Yes** | `200`, `401`, `404` | Retrieve sanitised execution artifact metadata and checksums |
| `POST` | `/api/v1/runs/{run_id}/verify` | **Yes** | `200`, `401`, `404` | Run deterministic post-execution verification on outputs and archives |
| `GET` | `/api/v1/runs/{run_id}/report` | **Yes** | `200`, `401`, `404` | Generate structured bilingual (en/hi) execution report |
| `POST` | `/api/v1/packages/export` | **Yes** | `200`, `401`, `404`, `422` | Export a portable `.ringflow` package (no secrets, paths, or grants) |
| `POST` | `/api/v1/packages/import` | **Yes** | `201`, `401`, `404`, `422` | Validate and import a `.ringflow` package into a local profile |
| `POST` | `/api/v1/packages/install` | **Yes** | `200`, `401`, `404`, `422` | Resolve target profile bindings and draft an ExecutionPlan requiring fresh consent |
| `POST` | `/api/v1/cloud/workflows/{id}/publish` | **Firebase** | `200`, `401`, `404`, `409` | Publish an immutable cloud workflow to public discovery |
| `GET` | `/api/v1/cloud/discover` | **Firebase** | `200`, `401` | Discover published public workflows (drafts remain private) |
| `POST` | `/api/v1/cloud/discover/{id}/versions/{vid}/import` | **Firebase** | `200`, `401`, `404` | Import a published immutable cloud workflow version to user library |

### Example: `GET /api/v1/capabilities`
```json
{
  "api_version": "v1",
  "execution_enabled": false,
  "capabilities": {
    "synthetic_sandbox": "available",
    "local_database": "available",
    "domain_persistence": "available",
    "workflow_versioning_foundation": "available",
    "execution_plan_persistence": "available",
    "approval_persistence": "available",
    "workflow_creation": "not_available",
    "dry_run": "not_available",
    "workflow_execution": "disabled",
    "human_approval": "not_available",
    "rollback": "not_available",
    "package_import": "not_available",
    "package_export": "not_available",
    "rings_integration": "blocked"
  },
  "supported_product_languages": ["en", "hi"],
  "implemented_api_languages": ["en"]
}
```

### Example: `POST /api/v1/sandbox/generate`
**Request:**
```json
{
  "scenario": "normal"
}
```
*(Allowed values: `"normal"`, `"mutated"`, `"security"`. Extra fields are rejected with `422`.)*

**Response (`201 Created`):**
```json
{
  "sandbox_id": "e917b52f54344132b5bad70bb987cf80",
  "scenario": "normal",
  "status": "created",
  "entry_count": 43
}
```

---

## 4. Suggested TypeScript Interfaces (Reference Only)

```ts
export interface ApiErrorResponse {
  error: {
    code: string;
    message: string;
    request_id: string;
  };
}

export interface HealthResponse {
  status: 'ok';
  service: string;
  version: string;
}

export interface ReadinessResponse {
  status: 'ready' | 'not_ready';
  checks: {
    database: 'available' | 'unavailable';
    configuration: 'valid' | 'invalid';
    runtime_storage: 'available' | 'unavailable';
  };
}

export type CapabilityState = 'available' | 'not_available' | 'disabled' | 'blocked';

export interface CapabilitiesResponse {
  api_version: string;
  execution_enabled: boolean;
  capabilities: {
    synthetic_sandbox: CapabilityState;
    workflow_creation: CapabilityState;
    dry_run: CapabilityState;
    workflow_execution: CapabilityState;
    human_approval: CapabilityState;
    rollback: CapabilityState;
    package_import: CapabilityState;
    package_export: CapabilityState;
    rings_integration: CapabilityState;
    local_database: CapabilityState;
  };
  supported_product_languages: string[];
  implemented_api_languages: string[];
}

export type SandboxScenario = 'normal' | 'mutated' | 'security';

export interface SandboxGenerateResponse {
  sandbox_id: string;
  scenario: SandboxScenario;
  status: 'created';
  entry_count: number;
}
```

---

## 5. Limitations & Future Roadmap
- Workflow planning, execution, dry-run, HITL approval/resume, rollback, and `.ringflow`/`.ringsflow` import/export are **not yet implemented** in Phase 02 and will be added incrementally in Phases 03–14.
