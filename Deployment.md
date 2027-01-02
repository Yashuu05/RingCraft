# RingCraft — Complete Hybrid Deployment Guide (100% Free Tier)

This guide explains how to deploy **RingCraft** efficiently on **free-tier cloud infrastructure** while preserving its local-first security model.

---

## 1. Understanding RingCraft's Hybrid Deployment Model

RingCraft is intentionally split into **three runtime surfaces** (`backend/core/config.py`, `backend/main.py`):

| Surface | Mode | Hosted Where (Free Tier) | What It Serves |
| :--- | :--- | :--- | :--- |
| **1. Web Frontend** | React + Vite (`dist/`) | **Cloudflare Workers** (`wrangler.jsonc`) | Landing page, Firebase Auth, Cloud Gallery, Dashboard, Agent Console, Workflows, `.ringflow` Packages, Settings |
| **2. Cloud Backend** | FastAPI `APP_MODE=CLOUD` | **Render Free Web Service** (`render.yaml`) | Stateless API: Firebase ID token verification, Cloud Profiles, Cloud Workflows, Immutable Versions, Public Discovery, User Library |
| **3. Local Desktop Runtime** | FastAPI `APP_MODE=LOCAL` | **User's Machine** (`127.0.0.1:8000`) | SQLite (15 tables), `DeterministicScannerService`, `DynamicPlannerService`, `DryRunService`, `ControlledExecutionService`, `GuardedToolDispatcher`, `RollbackService`, `.ringflow` import/export |

> **Important Architectural Rule:** In `CLOUD` mode, RingCraft **intentionally omits** all local filesystem routes (`/api/v1/sandbox*`, `/api/v1/profiles*`, `/api/v1/plans*`, `/api/v1/runs*`, `/api/v1/packages*` return `404`). A hosted server cannot and must not touch a user's local Windows files. For full workflow execution during demos, run the **Local Desktop Runtime** on `127.0.0.1:8000` alongside either the local or deployed frontend.

---

## 2. Complete Free-Tier Stack Summary

- **Frontend Hosting:** Cloudflare Workers Assets (`100,000` free requests/day) via `wrangler.jsonc`
- **Cloud Backend Hosting:** Render Free Web Service (`render.yaml`) or Docker (`Dockerfile`)
- **Cloud Auth & Database:** Firebase Authentication + Cloud Firestore **Spark Plan (Free)** (`firebase.json`, `firestore.rules`, `firestore.indexes.json`)
- **Local Database & Snapshots:** Embedded SQLite (`runtime_data/ringcraft.db`) + `.rings_undo/` (zero external DB cost)
- **LLM Providers (Free Options):** Groq Free Tier, Google Gemini Free Tier, or 100% offline **Ollama** (`qwen3:8b`)

---

## 3. Step 1 — Firebase Auth & Cloud Firestore Setup (Free Spark Plan)

1. **Create / Rotate Service Account Key (Security Requirement):**
   - In **Firebase Console → Project Settings → Service Accounts**, revoke any previously exposed key and generate a fresh private key JSON.
   - **Never** save this JSON inside the Git repository. Store it in a secure folder outside the repo (or upload it as a Render Secret File in Step 2).
2. **Enable Authentication Providers:**
   - In **Firebase Console → Authentication → Sign-in method**, enable **Email/Password** and **Google**.
3. **Deploy Firestore Security Rules & Composite Indexes:**
   ```powershell
   npm install -g firebase-tools
   firebase login
   firebase use incursion-ringcraft
   firebase deploy --only firestore
   ```
   This deploys:
   - `firestore.rules`: Enforces authenticated access, per-user ownership on `users/{uid}` and `users/{uid}/library`, private `DRAFT`s, public discovery only for `PUBLIC` + `PUBLISHED` workflows, immutable `versions`, and deny-by-default everywhere else.
   - `firestore.indexes.json`: Composite indexes for owner listing and public category/recency discovery.

---

## 4. Step 2 — Deploy Cloud Backend (`APP_MODE=CLOUD`) on Render (Free)

The repository already includes `render.yaml` and `Dockerfile` configured for `CLOUD` mode.

1. **Push your branch to GitHub** (ensure `.env` and service account JSONs are **not** committed).
2. **Create a Render Blueprint / Web Service:**
   - Go to [Render Dashboard](https://dashboard.render.com/) → **New + → Blueprint** (or **Web Service**) and connect `Yashuu05/RingCraft`.
   - Render automatically reads `render.yaml`:
     - **Plan:** `free`
     - **Runtime:** Python `3.11.9`
     - **Build:** `pip install -r requirements.txt`
     - **Start:** `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
     - **Health Check:** `/api/v1/health`
3. **Upload Firebase Service Account as a Render Secret File:**
   - In Render service → **Environment → Secret Files → Add Secret File**:
     - **Filename:** `/etc/secrets/firebase-adminsdk.json`
     - **Contents:** Paste your rotated Firebase Admin SDK JSON.
   - `render.yaml` already sets `GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/firebase-adminsdk.json`.
4. **Verify Environment Variables in Render:**
   - `APP_MODE=CLOUD`
   - `FIREBASE_ENABLED=true`, `FIREBASE_AUTH_ENABLED=true`, `FIREBASE_FIRESTORE_ENABLED=true`, `FIREBASE_PROJECT_ID=incursion-ringcraft`
   - `CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173","https://ringcraft-web.chillalyash2005.workers.dev"]` *(update if your Workers URL differs)*
   - `ALLOWED_HOSTS=["*.onrender.com","localhost","127.0.0.1"]`
   - Optional: `GROQ_API_KEY` / `GEMINI_API_KEY`
5. **Verify Cloud Backend Live:**
   - `https://<your-render-service>.onrender.com/api/v1/health` → `{"status":"ok"}`
   - `https://<your-render-service>.onrender.com/api/v1/cloud/status` → confirms Firebase Auth & Firestore readiness.

> **Free-Tier Note:** Render's free web service spins down after 15 minutes of inactivity (~30–50s cold start on first request). Ping `/api/v1/health` 1 minute before a live judge demo.

---

## 5. Step 3 — Deploy Frontend on Cloudflare Workers (Free)

The repository includes `wrangler.jsonc` configured to serve the Vite static build (`./dist`) as a Single-Page Application.

1. **Set Frontend Environment Variables (`.env` or CI build env):**
   ```env
   VITE_CLOUD_API_BASE_URL=https://<your-render-service>.onrender.com/api/v1
   VITE_LOCAL_API_BASE_URL=http://127.0.0.1:8000/api/v1

   VITE_FIREBASE_API_KEY=<your-web-api-key>
   VITE_FIREBASE_AUTH_DOMAIN=incursion-ringcraft.firebaseapp.com
   VITE_FIREBASE_PROJECT_ID=incursion-ringcraft
   VITE_FIREBASE_STORAGE_BUCKET=incursion-ringcraft.firebasestorage.app
   VITE_FIREBASE_MESSAGING_SENDER_ID=<sender-id>
   VITE_FIREBASE_APP_ID=<app-id>
   ```
   *(Note: `VITE_FIREBASE_*` keys are public client identifiers; security is enforced by Firebase Auth + `firestore.rules` + backend token verification.)*

2. **Build & Deploy:**
   ```powershell
   npm install --legacy-peer-deps
   npm run build
   npx wrangler login
   npx wrangler deploy
   ```
   This publishes `./dist` to `https://ringcraft-web.<your-subdomain>.workers.dev/`.

3. **Authorize Domain in Firebase:**
   - In **Firebase Console → Authentication → Settings → Authorized domains**, add your `*.workers.dev` domain so Google Sign-In and email redirects work.

---

## 6. Step 4 — Run the Local Desktop Execution Runtime (`APP_MODE=LOCAL`)

Whenever you run local file workflows (Scan, Plan, Dry-Run, Consent, Execute, HITL, Rollback, `.ringflow` export/import), run the local FastAPI backend on the demonstration machine:

```powershell
# 1. Activate Python 3.11 venv & migrate SQLite
.\.venv\Scripts\python.exe -m alembic upgrade head

# 2. Ensure .env has APP_MODE=LOCAL, a valid GROQ_API_KEY / GEMINI_API_KEY (or Ollama),
#    and CORS_ORIGINS includes your frontend origin (localhost:5173 and/or *.workers.dev)

# 3. Start local runtime (loopback-only)
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

- Copy the `LOCAL_API_TOKEN` from `.env` (or the startup log if auto-generated) and paste it into the UI's **Settings → Local Runtime Token** (stored in session memory only).

---

## 7. Alternative Free Cloud Backend Option (Docker on Render / Koyeb / Fly)

If you prefer container deployment, use the included `Dockerfile`:

```powershell
docker build -t ringcraft-cloud .
docker run -p 8000:8000 `
  -e APP_MODE=CLOUD `
  -e FIREBASE_ENABLED=true `
  -e FIREBASE_PROJECT_ID=incursion-ringcraft `
  -e FIREBASE_AUTH_ENABLED=true `
  -e FIREBASE_FIRESTORE_ENABLED=true `
  -e GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/firebase-adminsdk.json `
  -v C:\secure\firebase-adminsdk.json:/etc/secrets/firebase-adminsdk.json:ro `
  ringcraft-cloud
```

---

## 8. Pre-Demo Deployment Checklist

- [ ] Old exposed Firebase service account key revoked and rotated; new key stored outside Git.
- [ ] `firestore.rules` and `firestore.indexes.json` deployed to `incursion-ringcraft`.
- [ ] `*.workers.dev` added to Firebase Authorized Domains and Render `CORS_ORIGINS`.
- [ ] Render `/api/v1/health` and `/api/v1/cloud/status` returning `200 OK` (warmed up before demo).
- [ ] Local runtime (`127.0.0.1:8000`) running with `alembic upgrade head` and a working LLM provider (`GROQ_API_KEY`, `GEMINI_API_KEY`, or Ollama) for live local execution.
