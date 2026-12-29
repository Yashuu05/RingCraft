# RingCraft — Deterministic Permission Engine (Phase 04)

**Version:** `1.0.0` (`backend/security/policy_engine.py`)

---

## 1. Architecture & Components
- **`SecurityContext`** (`backend/security/security_context.py`): Server-constructed trusted context holding `application_mode`, `authenticated_local_profile_id`, `workflow_version_id`, `execution_plan_id`, `plan_hash`, `workflow_run_id`, `allowed_resource_bindings`, and `firebase_uid_only`.
- **`PolicyDecision`** (`backend/security/contracts.py`): Structured decision (`ALLOW`, `DENY`, `REQUIRE_APPROVAL`) with `PolicyReasonCode` (33 codes), `RiskLevel`, `action_fingerprint`, and `policy_version`. Not a reusable token or execution proof.
- **`PermissionEvaluator`** (`permission_evaluator.py`): Verifies manifest coverage (`PermissionManifest`) and active `PermissionGrant` records (profile, workflow version, execution plan, operation, resource, `GRANTED` status, UTC expiration, `grant_fingerprint`). Deny-by-default; partial coverage rejected.
- **`ExecutionPlanValidator`** (`plan_validator.py`): Verifies `APPROVED` status, expiry, recomputes canonical SHA-256 `plan_hash` from persisted steps, and validates exact `action_identifier`, `parameters`, and `action_fingerprint`.
- **`ApprovalEvaluator`** (`approval_evaluator.py`): Verifies `HITLApproval` records bound to `profile_id`, `workflow_run_id`, `action_fingerprint`, `plan_hash`, `APPROVED` status, and expiry.

---

## 2. 16-Step Evaluation Precedence (`DeterministicPolicyEngine.evaluate_action`)
1. Application mode (`CLOUD` or `firebase_uid_only` → hard `DENY`)
2. Trusted `SecurityContext` & profile ownership
3. Supported action identifier (unknown → `DENY`)
4. Execution plan integrity & `action_fingerprint` (`EXECUTION_AUTHORIZATION` mode)
5. `PathPolicyGuard` + `SensitiveResourcePolicy` + `RecursiveValidator` + `OperationPolicy` (hard-deny overrides grants and approvals)
6. `PermissionManifest` coverage
7. `PermissionGrant` verification
8. `HITLApproval` requirement & binding check
9. Fail-closed exception handler (`POLICY_EVALUATION_FAILED` → `DENY`)
