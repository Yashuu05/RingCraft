# RingCraft — Firebase Frontend Integration Guide (For Akhilesh)

**Frontend Stack:** React 18 + TypeScript + Vite (`src/`)  
**Firebase Project:** `incursion-ringcraft`

---

## 1. Environment Variables (`.env.local` in Frontend — Safe Public Web Config Only)
```env
VITE_FIREBASE_API_KEY=<YOUR_FIREBASE_WEB_API_KEY>
VITE_FIREBASE_AUTH_DOMAIN=incursion-ringcraft.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=incursion-ringcraft
VITE_FIREBASE_STORAGE_BUCKET=incursion-ringcraft.firebasestorage.app
VITE_FIREBASE_MESSAGING_SENDER_ID=<YOUR_MESSAGING_SENDER_ID>
VITE_FIREBASE_APP_ID=<YOUR_FIREBASE_WEB_APP_ID>
VITE_CLOUD_API_BASE_URL=http://127.0.0.1:8000/api/v1
VITE_LOCAL_API_BASE_URL=http://127.0.0.1:8000/api/v1
```
> **Never** place service account JSON, private keys, LLM API keys, or long-lived `LOCAL_API_TOKEN` values in `VITE_*` variables.

## 2. Authentication & Cloud API Flow
1. Initialize Firebase Web SDK (`initializeApp(firebaseConfig)`) and `getAuth(app)`.
2. On sign-in (`onAuthStateChanged`), retrieve a fresh ID token via `await user.getIdToken()`.
3. Call `POST /api/v1/auth/bootstrap` with `Authorization: Bearer <idToken>` (idempotent).
4. Read/update preferences via `GET /api/v1/auth/me` and `PATCH /api/v1/auth/me/preferences`.
5. Create/list private workflows & immutable versions via `/api/v1/cloud/workflows*`.
6. Keep `X-RingCraft-Token` separate for local runtime endpoints (`/api/v1/sandbox/generate`).
