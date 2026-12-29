

---

## 4. Phase 04 Remediation Status Traceability (2026-12-29)

| Finding ID | Original Severity | Phase 04 Remediation | Current Status | Supporting Tests | Remaining Dependency |
| :--- | :---: | :--- | :---: | :--- | :--- |
| **SEC-001** | `CRITICAL` | Implemented `PathPolicyGuard` + `DeterministicPolicyEngine` | `PARTIALLY_RESOLVED` | `test_path_policy.py`, `test_windows_path_security.py` | Phase 05 guarded tool dispatch |
| **SEC-002** | `HIGH` | `OperationPolicy` & `PathPolicyGuard` deny existing-file overwrites | `PARTIALLY_RESOLVED` | `test_security_policy_lifecycle.py` | Phase 05 `create_file` guard + Phase 06 backup |
| **SEC-003** | `HIGH` | `ApprovalEvaluator` binds approvals to plan hash & fingerprint | `PARTIALLY_RESOLVED` | `test_security_policy_lifecycle.py` | Phase 11 parent-graph pause/resume |
| **SEC-004** | `HIGH` | `SensitiveResourcePolicy` hard-denies sensitive files/dirs | `PARTIALLY_RESOLVED` | `test_sensitive_resource_and_recursive.py` | Phases 07–09 LLM data minimisation |
| **SEC-005** | `MEDIUM` | `ExecutionPlanValidator` recomputes `plan_hash` & verifies step match | `PARTIALLY_RESOLVED` | `test_security_policy_lifecycle.py` | Phase 05/08 deterministic executor |
| **SEC-006** | `MEDIUM` | Policy engine ignores LLM text; treats filenames as untrusted data | `PARTIALLY_RESOLVED` | `test_permission_plan_approval_and_engine.py` | Phases 07–09 agent hardening |
| **SEC-007** | `MEDIUM` | SQLite domain persistence + Alembic migrations (`Phase 03`) | `PARTIALLY_RESOLVED` | `test_migrations.py` | Phase 11 persistent LangGraph checkpoints |
| **SEC-008** | `LOW` | `RecursiveValidator` blocks sensitive members, self-output & limits | `PARTIALLY_RESOLVED` | `test_sensitive_resource_and_recursive.py` | Phase 05 `zip_folder` integration |
| **SEC-009** | `INFORMATIONAL` | Loopback, TrustedHost, CORS, `X-RingCraft-Token` (`Phase 02`) | `PARTIALLY_RESOLVED` | `test_api_security.py` | Future per-run workspace locking |
