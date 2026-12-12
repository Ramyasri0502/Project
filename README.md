# TrustVault – Secure Document Sharing System

TrustVault is a full-stack secure document sharing platform built with **React + Vite + Tailwind CSS** on the frontend, **Python FastAPI + SQLAlchemy + Alembic** on the backend, **PostgreSQL** for relational state and tamper-evident audit logging, and a **private object-storage bucket** (Supabase Storage in production, or a private non-web-served directory for offline local development).

---

## Architecture Overview

```
React (Vercel) ──HTTPS + HttpOnly Cookie + X-CSRF-Token──▶ FastAPI (Render)
                                                              │
                                 ┌────────────────────────────┴────────────────────────────┐
                                 ▼                                                         ▼
                      PostgreSQL (Supabase / Neon)                        Private Storage (Supabase Bucket)
                   - users, user_sessions (hashed tokens)                 - Never exposed via public URLs
                   - documents, document_shares                           - Accessed only via backend service-role
                   - audit_logs (SHA-256 hash chain + triggers)           - Streamed inline/attachment after authz
```

### Key Implementation Decisions (Beginner-Friendly Summary)

1. **Server-Side Sessions in PostgreSQL (`user_sessions`)**: Instead of stateless JWTs that cannot be revoked immediately before expiry, login issues an `HttpOnly` cookie containing a random token whose **SHA-256 hash** is stored in PostgreSQL. Logging out or disabling a user revokes the session instantly.
2. **Session-Bound CSRF Protection**: State-changing endpoints (`POST`, `PATCH`, `DELETE`) require an `X-CSRF-Token` header that matches the token stored on the active server-side session.
3. **Centralized Per-Request Authorization (`app/security/authorization.py`)**: Every document metadata, view, download, share, permission update, and delete request queries PostgreSQL for current ownership, role, and non-revoked shares (`revoked_at IS NULL`).
4. **Immediate Revocation Semantics**: Revoking a share sets `revoked_at = NOW()` in PostgreSQL. All **subsequent** view, download, and metadata requests fail immediately with HTTP `403`. *(Note: No web application can remotely delete files already downloaded to a user's disk or already rendered in a browser tab before revocation; TrustVault prevents all future server requests and disables HTTP caching with `Cache-Control: no-store, private`.)*
5. **Tamper-Evident Audit Chain (`app/services/audit.py`)**: Each audit record computes `current_hash = SHA256(canonical_fields + previous_hash)` inside a PostgreSQL transaction serialized via `pg_advisory_xact_lock`, and PostgreSQL `BEFORE UPDATE` / `BEFORE DELETE` triggers block modification or deletion of audit rows.

---

## Technology Stack

- **Frontend**: React 19, Vite 6, Tailwind CSS 4, React Router 7, Lucide Icons
- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2, Alembic, Pydantic Settings, Argon2 (`argon2-cffi`), HTTPX
- **Database**: PostgreSQL (psycopg3)
- **Private Storage**: Supabase Storage private bucket (`STORAGE_BACKEND=supabase`) or local private directory (`STORAGE_BACKEND=local`)
- **Testing**: `pytest` against a real PostgreSQL test database (no SQLite / in-memory mock DB)

---

## Prerequisites & Local Installation (Windows)

Verify installed tools:
```powershell
python --version
node --version
npm --version
git --version
psql --version
```

If **Node.js**, **PostgreSQL**, or **Python** are missing on Windows:

1. **Node.js LTS (includes `npm`)**:
   ```powershell
   winget install --exact OpenJS.NodeJS.LTS --source winget --accept-source-agreements --accept-package-agreements
   ```
   Or download from https://nodejs.org/
2. **PostgreSQL 16**:
   ```powershell
   winget install --exact PostgreSQL.PostgreSQL.16 --source winget --accept-source-agreements --accept-package-agreements
   ```
   Or download from https://www.postgresql.org/download/windows/
   Remember the `postgres` superuser password you choose during installation.

---

## Environment Variables

Copy the example environment files and configure your secrets (never commit `.env` files):

### Backend (`backend/.env`)
```powershell
Copy-Item backend\.env.example backend\.env
```
Key variables in `backend/.env`:
- `SECRET_KEY`: Random string (>= 32 chars)
- `DATABASE_URL`: `postgresql+psycopg://postgres:<PASSWORD>@localhost:5432/trustvault`
- `TEST_DATABASE_URL`: `postgresql+psycopg://postgres:<PASSWORD>@localhost:5432/trustvault_test`
- `FRONTEND_ORIGIN`: `http://localhost:5173` (or your Vercel URL in production)
- `COOKIE_SECURE`: `false` locally over HTTP; automatically forced `true` when `ENVIRONMENT=production`
- `COOKIE_SAMESITE`: `lax` for same-site local dev; `none` in cross-origin Vercel + Render production
- `MAX_FILE_SIZE_BYTES`: `10485760` (10 MB)
- `STORAGE_BACKEND`: `local` (dev/offline tests) or `supabase` (production)
- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET`: Required when `STORAGE_BACKEND=supabase`

### Frontend (`frontend/.env`)
```powershell
Copy-Item frontend\.env.example frontend\.env
```
- `VITE_API_BASE_URL`: Leave empty locally (Vite proxies `/api` to `http://localhost:8000`). Set to your Render backend URL in Vercel.

---

## Database & Storage Setup

1. Create the PostgreSQL databases:
   ```sql
   CREATE DATABASE trustvault;
   CREATE DATABASE trustvault_test;
   ```
2. Run Alembic migrations from `backend/`:
   ```powershell
   cd d:\snovasys\backend
   d:\snovasys\.venv\Scripts\python.exe -m alembic upgrade head
   ```
3. *(Optional production DB hardening)* Apply least-privilege database role permissions from `backend/db_least_privilege.sql`.
4. *(Optional demo accounts)* Seed demo users:
   ```powershell
   cd d:\snovasys\backend
   d:\snovasys\.venv\Scripts\python.exe -m app.seed
   ```
   Default seeded demo accounts (override passwords with `DEMO_USER_PASSWORD` / `DEMO_ADMIN_PASSWORD` env vars):
   - Owner: `alice@trustvault.demo` / `TrustVaultDemo!2026`
   - Recipient: `bob@trustvault.demo` / `TrustVaultDemo!2026`
   - Admin: `admin@trustvault.demo` / `TrustVaultAdmin!2026`
5. **Private Supabase Storage Setup**:
   - Create a **private** bucket (e.g. `trustvault-private`) in Supabase Storage with public access **disabled**.
   - Never place `SUPABASE_SERVICE_ROLE_KEY` in `frontend/`.

---

## Running Locally

### 1. Start the Backend
```powershell
cd d:\snovasys\backend
d:\snovasys\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Start the Frontend
```powershell
cd d:\snovasys\frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Running Automated Security Tests

Tests run against **real PostgreSQL** (`TEST_DATABASE_URL`) and execute Alembic migrations, triggers, Argon2 hashing, CSRF checks, RBAC, IDOR checks, revocation, and concurrent audit writes:

```powershell
cd d:\snovasys\backend
d:\snovasys\.venv\Scripts\python.exe -m pytest -v
```

---

## Deployment Instructions

### 1. Database & Storage (Supabase / Neon)
- Provision PostgreSQL on Supabase or Neon and obtain the connection string.
- Create a **private** storage bucket in Supabase (`trustvault-private`).

### 2. Backend (Render)
- Deploy using `render.yaml` (root directory: `backend`).
- Configure secret env vars (`DATABASE_URL`, `FRONTEND_ORIGIN`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`).
- Build command runs `pip install -r requirements.txt && alembic upgrade head`.

### 3. Frontend (Vercel)
- Import repository with root directory `frontend`.
- Framework preset: Vite.
- Set `VITE_API_BASE_URL` to your Render service URL (e.g. `https://trustvault-api.onrender.com`).
- `frontend/vercel.json` handles SPA client routing.
