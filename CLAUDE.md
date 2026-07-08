# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

License-gated access hub: FastAPI backend (SQLite + SQLAlchemy 2.x, JWT in httpOnly cookie) and React/Vite/TypeScript frontend. Users can only open services they hold an ACTIVE, unexpired license for; admins grant/revoke licenses.

## Commands

Backend (from `backend/`):
- `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt` — setup (runtime + test deps; `requirements.txt` alone is runtime-only, used by the Docker image)
- `.venv/bin/uvicorn app.main:app --reload --port 8000` — run dev server (tables + seed data auto-created on startup)

Frontend (from `frontend/`):
- `npm install` — setup
- `npm run dev` — dev server on :5173 (proxies `/api` to :8000)
- `npm run build` — typecheck (`tsc -b`) + production build; this is the lint/typecheck gate

Full stack: `docker compose up --build` (frontend :5173, backend :8000).

Backend tests (from `backend/`): `.venv/bin/python -m pytest` — pytest + TestClient against a throwaway SQLite file (`tests/conftest.py` sets `DATABASE_URL` before app import; each test gets a fresh seeded schema). Run a single test with `.venv/bin/python -m pytest tests/test_access.py::test_expired_license_denies_access`.

## Architecture

- Auth flow: `POST /api/auth/login` sets the `furven_access_token` httpOnly cookie; `app/deps.py` (`get_current_user`, `require_admin`) validates it on protected routes. The frontend never reads the token — the Vite proxy keeps API calls same-origin.
- License gate: `License.is_currently_active()` in `backend/app/models.py` is the single source of truth (status must be ACTIVE and `expires_at` not past). Both `/api/access/check/{code}` and `/api/me/services` rely on it. Frontend service pages call the access-check endpoint before rendering.
- One license row per (user, service): granting again reactivates the existing row (see `routers/admin.py`).
- Seed data lives in `backend/app/seed.py` (idempotent, runs in the FastAPI lifespan). Demo accounts: admin@example.com/REDACTED_LEGACY_DEMO_PASSWORD, user@example.com/REDACTED_LEGACY_DEMO_PASSWORD (Receipt OCR only).
- Frontend route → service mapping is declared in `frontend/src/App.tsx`; API types and client are in `frontend/src/api.ts`.
- API responses serialize datetimes as UTC with a `Z` suffix via `UTCDateTime` in `backend/app/schemas.py` (SQLite returns naive datetimes that are actually UTC).
- CI (`.github/workflows/ci.yml`) runs backend pytest and the frontend build on every push/PR.
