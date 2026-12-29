# RingCraft — Firebase Security Architecture (Phase 03B)

---

## 1. Credential & Mode Protections
- `.gitignore` excludes `*firebase-adminsdk*.json`, `serviceAccountKey.json`, `Service key.json`, and `.env`.
- `GOOGLE_APPLICATION_CREDENTIALS` is stored as `SecretStr` in `backend/core/config.py` (never logged or returned in API responses).
- `APP_MODE=CLOUD` fails closed if `FIREBASE_ENABLED`, `FIREBASE_PROJECT_ID`, `FIREBASE_AUTH_ENABLED`, or `FIREBASE_FIRESTORE_ENABLED` are missing, or if emulator hosts are set.
- `APP_MODE=CLOUD` omits `/api/v1/sandbox/generate` completely (`404`).

## 2. Authentication & Authorisation Separation
- **Cloud Routes:** Require `Authorization: Bearer <Firebase ID token>` verified via `firebase_admin.auth.verify_id_token(..., check_revoked=True)` with `aud`/`iss` project checks.
- **Local Routes:** Require `X-RingCraft-Token` (`require_local_api_auth`). A Firebase ID token **never** grants local filesystem permissions or bypasses `X-RingCraft-Token`.
- **Admin SDK Ownership Enforcement:** Because Firebase Admin SDK bypasses Firestore Security Rules, `CloudWorkflowService` derives `owner_uid` strictly from `AuthenticatedPrincipal.firebase_uid` and returns uniform `404` on cross-user access.

## 3. Firestore Security Rules & Indexes
- `firestore.rules` denies all direct client reads and writes (`allow read, write: if false;`) for the server-mediated architecture.
- `firestore.indexes.json` defines the composite index on `workflows` (`owner_uid ASC, updated_at DESC`).
- **Deployment Status:** Proposed locally only — **NOT deployed** to `incursion-ringcraft`.
