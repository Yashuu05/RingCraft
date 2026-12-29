# RingCraft — Domain Contracts & State Machines (Phase 03)

All Pydantic v2 domain contracts live in `backend/schemas/`, enums in `backend/domain/enums.py`, and state machines in `backend/domain/transitions.py`.

---

## 1. Contract Separation

| Domain Area | Create / Input Schema | Read / Public Schema | Key Invariants |
| :--- | :--- | :--- | :--- |
| **Profiles & Bindings** | `UserProfileCreate`, `EnvironmentBindingCreate` | `UserProfileRead`, `EnvironmentBindingRead` | `EnvironmentBindingRead` omits `local_reference`; bindings do not grant permissions. |
| **Workflows & Versions** | `WorkflowCreate`, `WorkflowVersionCreate`, `PortableWorkflowDefinition` | `WorkflowRead`, `WorkflowVersionRead` | `PortableWorkflowDefinition` rejects absolute Windows/POSIX paths; versions are immutable. |
| **Packages (Internal)** | `WorkflowPackageMetadataCreate` | `WorkflowPackageMetadata` | Internal RingCraft metadata only; not an official Rings schema. |
| **Permissions** | `PermissionManifest`, `PermissionRequest`, `PermissionGrantCreate` | `PermissionGrantRead` | Rejects wildcard scopes (`*`, `/`, `C:\`); deny-by-default. |
| **Execution Plans** | `ExecutionPlanCreate`, `ExecutionPlanStepSchema` | `ExecutionPlanRead`, `ExecutionPlanStepRead` | Rejects duplicate `step_key` / `sequence_number`, self-deps, missing deps, and cycles. |
| **Runs & Steps** | `WorkflowRunCreate` | `WorkflowRunRead`, `StepExecutionRead` | Cross-profile and cross-plan mismatches rejected. |
| **HITL Approvals** | `HITLApprovalCreate`, `ApprovalDecision` | `HITLApprovalRead` | Bound to `action_fingerprint` + `plan_hash`; terminal decisions protected; CAS-guarded. |
| **Audit & Recovery** | — | `AuditLogRead`, `ExecutionArtifactRead`, `TransactionJournalRead`, `RollbackSnapshotRead` | Read-only exposure; no raw secrets or local paths. |

---

## 2. Canonical State Machines (`backend/domain/transitions.py`)

- **Workflow:** `DRAFT -> ACTIVE -> ARCHIVED` (or `DRAFT -> ARCHIVED`)
- **ExecutionPlan:** `DRAFT / PENDING_APPROVAL -> APPROVED | REJECTED | SUPERSEDED | EXPIRED` (`APPROVED` cannot revert to `DRAFT`)
- **WorkflowRun:** `PENDING -> RUNNING <-> AWAITING_APPROVAL -> COMPLETED | COMPLETED_WITH_ERRORS | FAILED | CANCELLED` → eligible terminal states may enter `ROLLBACK_PENDING -> ROLLING_BACK -> ROLLED_BACK | ROLLBACK_FAILED`
- **LangGraph Status Mapping (`LANGGRAPH_STATUS_MAP`):** `"awaiting_approval" -> AWAITING_APPROVAL`, `"completed" -> COMPLETED`, `"completed_with_errors" -> COMPLETED_WITH_ERRORS`, `"failed" -> FAILED`.
- **HITLApproval:** `PENDING -> APPROVED | REJECTED | EXPIRED | CANCELLED` (terminal states immutable; identical repeat is idempotent; conflicting repeat raises `ApprovalConflictError`).
