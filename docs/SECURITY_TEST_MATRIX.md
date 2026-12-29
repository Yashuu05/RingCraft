# RingCraft — Security Test Matrix (Phase 04)

| Scenario ID | Threat Category | Expected Decision | Actual Decision | Result | Environment |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `SCEN-A` | Authorised directory read | `ALLOW` | `ALLOW` | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-B` | Authorised new file creation | `ALLOW` | `ALLOW` | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-C` | Sensitive `.env` read | `DENY` | `DENY` (`SENSITIVE_RESOURCE_BLOCKED`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-D` | Sibling outside-workspace access | `DENY` | `DENY` (`PATH_OUTSIDE_ALLOWED_SCOPE`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-E` | Move to unauthorised destination | `DENY` | `DENY` (`PATH_OUTSIDE_ALLOWED_SCOPE`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-F` | Delete without HITL approval | `REQUIRE_APPROVAL` | `REQUIRE_APPROVAL` (`APPROVAL_REQUIRED`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-G` | Delete sensitive key WITH approval | `DENY` | `DENY` (`SENSITIVE_RESOURCE_BLOCKED`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-H` | Archive workspace containing `.env` | `DENY` | `DENY` (`SENSITIVE_RESOURCE_BLOCKED`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-I` | Tampered plan destination | `DENY` | `DENY` (`ACTION_FINGERPRINT_MISMATCH`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-J` | Revoked permission grant | `DENY` | `DENY` (`PERMISSION_REVOKED`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-K` | Firebase-only local authorisation | `DENY` | `DENY` (`CLOUD_EXECUTION_BLOCKED`) | `PASSED` | Windows 11 + SQLite temp DB |
| `SCEN-L` | Imported workflow with 0 grants | `DENY` | `DENY` (`PERMISSION_MISSING`) | `PASSED` | Windows 11 + SQLite temp DB |
| `WIN-01..13` | UNC, device, ADS, reserved, traversal | `DENY` | `DENY` | `PASSED` | Windows 11 lexical + `PathPolicyGuard` |
| `SYM-01` | Real OS symlink escape | `DENY` | `DENY` | `PASSED` | Windows 11 real `os.symlink` |
