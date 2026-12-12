# TrustVault – AI Assistance & Engineering Log

This file records significant AI-assisted implementation steps, issues caught during development, fixes applied, and verification status.

---

## Entry 1: Workspace Inspection & Missing Runtime Discovery
- **Prompt / Goal**: Inspect `d:\snovasys` and verify Python, Node.js, npm, Git, and PostgreSQL availability before implementing TrustVault.
- **Findings**:
  - `d:\snovasys` was initially empty (not a Git repo).
  - Git `2.55.0.windows.2` and Python `3.13.9` (via `C:\Users\ramya\anaconda3\python.exe`) were present.
  - `node`, `npm`, and `psql` (PostgreSQL) were not installed on the system.
  - Initial `winget search` invoked without `--source winget --accept-source-agreements` paused on an interactive Microsoft Store terms prompt and was cancelled cleanly.
- **Change Made**: Created a project-local Python virtual environment at `d:\snovasys\.venv`, installed all backend packages from `backend/requirements.txt`, and documented exact non-interactive `winget` commands in `README.md` for installing Node.js LTS and PostgreSQL 16.

---

## Entry 2: Database Schema & Immutable Audit Log Design
- **Prompt / Goal**: Design SQLAlchemy models and Alembic migration `0001_initial_schema.py` with PostgreSQL `BEFORE UPDATE` / `BEFORE DELETE` triggers on `audit_logs`.
- **Issue Caught During Design**:
  - Initially considered adding foreign keys with `ON DELETE SET NULL` from `audit_logs.document_id` to `documents.id` and `audit_logs.actor_user_id` to `users.id`.
  - **Why that would fail**: Deleting a document (or user) would cause PostgreSQL to execute `UPDATE audit_logs SET document_id = NULL`, which would immediately be blocked by our `trg_audit_logs_no_update` immutability trigger and also destroy forensic linkage!
- **Change Made**: Stored `actor_user_id`, `document_id`, and `target_user_id` on `audit_logs` as plain indexed `UUID` columns without cascading `ON DELETE` foreign keys, preserving immutable historical records even after document deletion.
- **Verification Status**: Migration file written; live execution against PostgreSQL awaits local PostgreSQL installation.

---

## Entry 3: Hash-Chain Timestamp Precision & Concurrency Serialization
- **Prompt / Goal**: Implement `compute_audit_hash()`, `record_audit_event()`, and `verify_audit_chain()` for G5 audit integrity.
- **Issues Prevented**:
  1. Calling `datetime.isoformat()` without `timespec="microseconds"` omits `.000000` whenever a timestamp falls exactly on a whole second, which would cause hash mismatches when reading `TIMESTAMPTZ` back from PostgreSQL. Standardized on `.astimezone(timezone.utc).isoformat(timespec="microseconds")`.
  2. Concurrent requests inserting into `audit_logs` could read the same `previous_hash` before committing and fork the hash chain. Added `SELECT pg_advisory_xact_lock(987654321)` inside `record_audit_event()` so concurrent audit writes serialize cleanly within their transaction.
- **Verification Status**: Automated tests written in `backend/tests/test_security_gates.py` and `backend/tests/test_security_extended.py`; pending live PostgreSQL run.

---

## Entry 4: FastAPI Backend Route & App Verification
- **Prompt / Goal**: Implement FastAPI routers (`auth`, `documents`, `shares`, `audit`, `admin`) and verify application import.
- **Issue Encountered**: Running `python -c "from app.main import app; print([r.path for r in app.routes])"` failed with `AttributeError: '_IncludedRouter' object has no attribute 'path'` on FastAPI `0.168.0`.
- **Change / Verification**: Inspected `app.openapi()['paths'].keys()` instead, confirming all 21 API routes (`/health`, `/api/auth/*`, `/api/documents/*`, `/api/documents/{document_id}/shares*`, `/api/audit*`, `/api/admin/*`) load cleanly with exit code `0`.

---

## Entry 5: Frontend Dashboard & Security Test Suite
- **Prompt / Goal**: Implement React + Vite + Tailwind frontend pages and pytest G1–G5 + extended security tests.
- **Current Status**:
  - Frontend code (`frontend/src/*`) and pytest test suite (`backend/tests/*`) have been written.
  - Live `pytest` execution against PostgreSQL is pending local PostgreSQL installation or a remote PostgreSQL `DATABASE_URL`.

---

## Entry 6: Node.js Installation & Frontend Build Verification
- **Prompt / Goal**: Install Node.js LTS (`OpenJS.NodeJS.LTS` v26.15.0) and verify frontend dependencies and production Vite build.
- **Issues Encountered**:
  1. PowerShell script execution policy blocked `npm.ps1` (`PSSecurityException`). Used `npm.cmd` instead.
  2. Running `npm.cmd install` in the network-isolated sandbox timed out; re-ran `npm.cmd install` outside the sandbox (`84` packages installed, `0` vulnerabilities), then ran `npm.cmd run build` inside the sandbox.
- **Verification**:
  - `npm.cmd run build` (`vite v6.4.6`) succeeded in `2.38s`, producing `dist/index.html`, `dist/assets/index-BkFQy37c.css`, and `dist/assets/index-CvCEamcQ.js`.

---

## Entry 7: PostgreSQL 16 Setup, Live Migrations & Security Test Suite Execution
- **Prompt / Goal**: Install PostgreSQL 16 (`16.16-4`), create `trustvault` and `trustvault_test` databases, apply Alembic migrations, seed demo accounts, and run the full `pytest` G1–G5 + extended security test suite.
- **Errors Encountered & Fixes**:
  1. Initial `pytest` run failed on 12 of 14 tests because `email-validator` rejected `.local` (`@test.local`, `@trustvault.local`) as a reserved/special-use domain (`422 Unprocessable Entity`). Updated test fixtures and assertions to use RFC 2606 `@example.com` addresses.
  2. Added RFC 5987 UTF-8 filename encoding in `Content-Disposition` headers (`backend/app/routers/documents.py`), trailing-slash normalization on `FRONTEND_ORIGIN` CORS matching, a production `SECRET_KEY` startup guard (`backend/app/main.py`), and an oversized file upload (`413`) test case (`backend/tests/test_security_extended.py`).
- **Tests Performed**:
  - `alembic upgrade head` against PostgreSQL 16.16 (`trustvault`): succeeded.
  - `python -m app.seed`: seeded demo accounts (`alice@trustvault.demo`, `bob@trustvault.demo`, `admin@trustvault.demo`).
  - `python -m pytest -v` against PostgreSQL 16.16 (`trustvault_test`): **14 passed** in `4.79s` (covering G1–G5, unauthenticated access, expired sessions, invalid/oversized uploads, SQLi, CSRF, privilege escalation/admin RBAC, duplicate share prevention, concurrent audit writes, and transaction rollback atomicity).
  - Live `uvicorn` smoke test on `/health`: returned `{"status":"ok","service":"TrustVault"}`.
