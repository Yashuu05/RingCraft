# RingCraft — Firebase Setup & Verification Guide (Phase 03B)

**Project ID:** `incursion-ringcraft`  
**SDK:** `firebase-admin 7.8.0`

---

## 1. Credential Handling (IMPORTANT)
> **Security Alert:** `incursion-ringcraft-firebase-adminsdk-fbsvc-b0f62c94e6.json` was found tracked in Git commit `a36b4ad`. **Revoke and replace this service account key in the Google Cloud / Firebase Console immediately**, remove it from Git tracking (`git rm --cached incursion-ringcraft-firebase-adminsdk-fbsvc-b0f62c94e6.json`), and store replacement keys **outside** the repository, referenced via `GOOGLE_APPLICATION_CREDENTIALS`.

## 2. Environment Variables
- `APP_MODE=LOCAL` (or `CLOUD` / `TEST`)
- `FIREBASE_ENABLED=false` (defaults to `false` for offline `LOCAL` mode; must be `true` in `CLOUD` mode)
- `FIREBASE_PROJECT_ID=incursion-ringcraft`
- `FIREBASE_AUTH_ENABLED=true` / `FIREBASE_FIRESTORE_ENABLED=true`
- `FIREBASE_STORAGE_ENABLED=false` (deferred to Phase 13; billing not activated)
- `GOOGLE_APPLICATION_CREDENTIALS=/path/to/outside-repo-key.json` (or use Application Default Credentials on Cloud Run)

## 3. Emulator Configuration (`firebase.json`)
- Auth Emulator: `127.0.0.1:9099` (`FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099`)
- Firestore Emulator: `127.0.0.1:8080` (`FIRESTORE_EMULATOR_HOST=127.0.0.1:8080`)
- Emulator hosts are **forbidden** in `APP_MODE=CLOUD`.

## 4. Live Verification Status
- Live Firebase connectivity was **NOT_VERIFIED** in Phase 03B because the discovered service account key was committed to Git (`a36b4ad`) and live credential use was stopped per security policy.
