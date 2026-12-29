# RingCraft — Hybrid Firebase & Local Architecture (Phase 03B)

**Firebase Project:** `incursion-ringcraft`  
**Application Modes:** `LOCAL` (default), `CLOUD`, `TEST`

---

## 1. Hybrid Responsibility Split

| Layer | Authoritative Persistence | Responsibilities | Strictly Excluded |
| :--- | :--- | :--- | :--- |
| **LOCAL Runtime** (`APP_MODE=LOCAL`) | SQLite + SQLAlchemy (15 tables) | Local profiles, `EnvironmentBinding`, `ExecutionPlan`, `PermissionGrant`, `WorkflowRun`, `StepExecution`, `HITLApproval`, `AuditLog`, `RollbackSnapshot`, synthetic sandbox | Direct cloud execution without local consent |
| **CLOUD Backend** (`APP_MODE=CLOUD`) | Firebase Auth + Cloud Firestore | Firebase ID token verification, `users/{uid}`, `workflows/{workflow_id}`, `versions/{version_id}`, `users/{uid}/library/{entry_id}`, portable workflow library | `local_reference`, absolute paths, `PermissionGrant`, `HITLApproval`, `AuditLog`, `RollbackSnapshot`, `TransactionJournalEntry`, service account keys, LLM keys |

---

## 2. Local Identity Mapping & Data Transfer
- `user_profiles.firebase_uid` (nullable, unique, Alembic revision `92baea5d09e5`) optionally links a local SQLite profile to a verified Firebase UID **only with explicit user consent**. Offline profiles (`firebase_uid=None`) remain fully functional.
- `backend/services/cloud_transfer.py` converts between `WorkflowVersion` and `CloudWorkflowVersionRead` with canonical SHA-256 hash verification and zero automatic permission grants.
- **Deployment Target:** React frontend on Firebase Hosting / Vercel; stateless `CLOUD` FastAPI (`Dockerfile` + `.dockerignore`) on Google Cloud Run with an attached runtime service account (ADC); local Windows execution via `LOCAL` FastAPI + SQLite.
