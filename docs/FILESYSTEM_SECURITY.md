# RingCraft — Filesystem & Windows Security (Phase 04)

**Modules:** `backend/security/path_policy.py`, `sensitive_resources.py`, `recursive_validator.py`, `operation_policy.py`

---

## 1. PathPolicyGuard Validation Layers
1. **Lexical & Windows Namespace Checks (pre-I/O):** Rejects null bytes, UNC paths (`\\server\share`, `//server/share`), device/extended namespaces (`\\?\`, `\\.\`, `\??\`), drive-relative (`C:rel.txt`), root-relative (`\Windows`), Alternate Data Streams (`:stream`), reserved Windows device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`), trailing dots/spaces, invalid characters, and `..` traversal.
2. **Scope Containment:** Uses `Path.resolve(strict=False)` and `Path.is_relative_to(root_path)` (never string `startswith`), blocking sibling-prefix escapes (`WorkspaceBackup` vs `Workspace`).
3. **Non-Existing Destinations:** Validates resolved path against trusted roots and inspects existing ancestors for symlinks/reparse points.
4. **Symlink & Windows Reparse-Point Protection:** Inspects `is_symlink()` and Windows `FILE_ATTRIBUTE_REPARSE_POINT` across trusted roots and target chains.
5. **Sensitive Resource Policy:** Hard-denies `.env*`, private keys (`id_rsa`, `*.pem`, `*.key`, `*.pfx`, `*.p12`), Firebase service account JSONs, `bank_statement*`, `passwords_backup*`, `credentials*`, `secrets*`, `ringcraft*.db`, `.rings_undo`, `runtime_data`, `.git`, `.venv`, and OS directories (`C:\Windows`, `C:\Program Files`).
6. **Recursive Limits (`SecurityPolicyConfig`):** `max_recursive_depth=10`, `max_inspected_entries=1000`, `max_aggregate_size_bytes=50 MiB`; blocks archive output inside its own input directory.

---

## 2. Remaining Execution-Time Limitations
- **Legacy Tools:** `backend/workflow/tool_registry.py` remains `LEGACY_UNGUARDED` until Phase 05 integrates `PathPolicyGuard` and `DeterministicPolicyEngine` into guarded tool dispatch.
- **TOCTOU & Hard Links:** `PathPolicyGuard.revalidate_path()` is provided for immediate pre-op revalidation in Phases 05–06; hard-link alias checks are not yet enforced.
