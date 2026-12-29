# RingCraft — Database Architecture (Phase 03)

**Engine:** SQLite + SQLAlchemy 2.x (`DeclarativeBase` in `backend/core/database.py`, `PRAGMA foreign_keys=ON`)  
**Migrations:** Alembic (`alembic.ini`, `migrations/`)

---

## 1. Domain Entity Relationship Diagram

```mermaid
erDiagram
    user_profiles ||--o{ environment_bindings : owns
    user_profiles ||--o{ workflow_definitions : owns
    user_profiles ||--o{ workflow_versions : creates
    user_profiles ||--o{ permission_grants : grants
    user_profiles ||--o{ execution_plans : owns
    user_profiles ||--o{ workflow_runs : owns
    user_profiles ||--o{ hitl_approvals : decides
    user_profiles ||--o{ audit_logs : actor

    workflow_definitions ||--o{ workflow_versions : versions
    workflow_versions ||--o{ workflow_packages : packages
    workflow_versions ||--o{ permission_grants : scopes
    workflow_versions ||--o{ execution_plans : instantiates
    workflow_versions ||--o{ workflow_runs : runs

    execution_plans ||--o{ execution_plan_steps : contains
    execution_plans ||--o{ permission_grants : binds
    execution_plans ||--o{ workflow_runs : executes

    workflow_runs ||--o{ step_executions : attempts
    workflow_runs ||--o{ hitl_approvals : gates
    workflow_runs ||--o{ audit_logs : logs
    workflow_runs ||--o{ execution_artifacts : produces
    workflow_runs ||--o{ transaction_journal_entries : journals
    workflow_runs ||--o{ rollback_snapshots : snapshots

    execution_plan_steps ||--o{ step_executions : executes
    step_executions ||--o{ hitl_approvals : triggers
    step_executions ||--o{ audit_logs : records
    step_executions ||--o{ execution_artifacts : outputs
    step_executions ||--o{ transaction_journal_entries : records
    transaction_journal_entries ||--o{ rollback_snapshots : backs_up
```

---

## 2. Table Inventory & Constraints

| Table | Primary Key | Key Foreign Keys (`ondelete="RESTRICT"`) | Key Uniqueness & Check Constraints |
| :--- | :--- | :--- | :--- |
| `user_profiles` | `id` (UUID) | — | `status IN ('ACTIVE', 'DISABLED')` |
| `environment_bindings` | `id` (UUID) | `profile_id -> user_profiles.id` | `UQ(profile_id, binding_key)`, `resource_type`, `verification_status` |
| `workflow_definitions` | `id` (UUID) | `owner_profile_id -> user_profiles.id` | `source`, `status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')` |
| `workflow_versions` | `id` (UUID) | `workflow_id`, `created_by_profile_id` | `UQ(workflow_id, version_number)`, `version_number >= 1` |
| `workflow_packages` | `id` (UUID) | `workflow_version_id` | `validation_status`, `package_size_bytes >= 0` |
| `permission_grants` | `id` (UUID) | `profile_id`, `workflow_version_id`, `execution_plan_id` | `operation`, `status` |
| `execution_plans` | `id` (UUID) | `workflow_version_id`, `profile_id` | `UQ(workflow_version_id, profile_id, plan_revision)`, `plan_revision >= 1` |
| `execution_plan_steps` | `id` (UUID) | `execution_plan_id` | `UQ(execution_plan_id, step_key)`, `UQ(execution_plan_id, sequence_number)` |
| `workflow_runs` | `id` (UUID) | `workflow_version_id`, `execution_plan_id`, `profile_id` | `UQ(idempotency_key)`, `UQ(thread_id)`, 12-state `status` check |
| `step_executions` | `id` (UUID) | `workflow_run_id`, `execution_plan_step_id` | `UQ(workflow_run_id, execution_plan_step_id, attempt_number)`, `UQ(idempotency_key)` |
| `hitl_approvals` | `id` (UUID) | `workflow_run_id`, `step_execution_id`, `profile_id` | `approval_type`, `risk_level`, `status` |
| `audit_logs` | `id` (UUID) | `workflow_run_id`, `profile_id`, `step_execution_id` | `sequence_number >= 1`, `severity` |
| `execution_artifacts` | `id` (UUID) | `workflow_run_id`, `step_execution_id` | `artifact_type`, `verification_status`, `size_bytes >= 0` |
| `transaction_journal_entries` | `id` (UUID) | `workflow_run_id`, `step_execution_id` | `UQ(workflow_run_id, sequence_number)`, `status` |
| `rollback_snapshots` | `id` (UUID) | `workflow_run_id`, `journal_entry_id` | `snapshot_type`, `status` |

---

## 3. Conventions, Security & Limitations

- **Deletion Policy:** All foreign keys use `ondelete="RESTRICT"` so audit history, approval decisions, and execution evidence are never silently cascaded away. Workflows use archival (`ARCHIVED` + `archived_at`).
- **UTC Timestamps:** `UTCDateTime` (`backend/models/base.py`) binds UTC datetimes and normalizes naive SQLite values back to UTC on load.
- **Canonical Hashing (`backend/domain/hashing.py`):** SHA-256 over UTF-8 compact sorted JSON (`sort_keys=True`, `separators=(",", ":")`). Unsigned checksums verify integrity only, not publisher authenticity.
- **Audit Log Limitation:** `AuditLogRepository` enforces append-only semantics at the application layer; SQLite does not provide cryptographic tamper-proofing against direct file modification.
- **Deferred Phases:** Phase 04 adds deterministic `PathPolicyGuard`; Phase 06 adds real `.rings_undo/` snapshots and rollback execution.
