# Furven Access Hub

**A lightweight authentication, authorization, and license-based access hub for small private SaaS tools — log in once, and only see the tools you're licensed for.**

> This is a compact portfolio MVP, deliberately kept small. It demonstrates how I structure a full-stack project — auth, role/license-based authorization, a typed API client, tests, and Docker — without the noise of a large codebase. It is not production-hardened (see [Limitations](#limitations)).

---

## Table of contents

- [The problem](#the-problem)
- [Target users](#target-users)
- [Core features](#core-features)
- [Architecture overview](#architecture-overview)
- [Project structure](#project-structure)
- [Authentication & authorization flow](#authentication--authorization-flow)
- [License-based access control flow](#license-based-access-control-flow)
- [Data model (ERD)](#data-model-erd)
- [API endpoints](#api-endpoints)
- [Local setup](#local-setup)
- [Docker setup](#docker-setup)
- [Test accounts](#test-accounts)
- [Tests](#tests)
- [Screenshots](#screenshots)
- [Future roadmap](#future-roadmap)
- [Limitations](#limitations)

---

## The problem

When you build several small internal or private SaaS tools (an OCR utility, an RPA dashboard, a prompt manager…), each one tends to reimplement the same things: login, sessions, "who is allowed in here?". Handing a tool to one user but not another usually ends up as ad-hoc if-statements scattered across each app.

Furven Access Hub centralizes that concern: **one login, one user store, and a per-user, per-service license** that decides which tools a user can open. Individual tools stay thin — they just ask the hub "does this user hold an active license for me?".

## Target users

- **Solo developers / small teams** running a handful of private tools who want a single gate in front of them.
- **Admins** (tool owners) who need to grant or revoke a person's access to a specific tool without touching code.
- **End users** who want one dashboard showing exactly the tools they can use.

## Core features

- **Authentication** — register / login / logout with bcrypt-hashed passwords; the session is a JWT stored in an **httpOnly cookie**, so tokens are never exposed to JavaScript.
- **Role-based authorization** — `ADMIN` and `USER` roles; admin APIs and pages are enforced server-side.
- **License-based access control** — a user can open a service only with an `ACTIVE`, unexpired license; `REVOKED` and expired licenses are denied with an explicit reason.
- **User dashboard** — profile, cards for accessible services, license history, and a clear empty state.
- **Admin dashboard** — user list, service list, license table with live status, and grant/revoke controls (re-granting reactivates the existing license instead of duplicating it).
- **Auth hardening** — login rate limiting (per IP + email), timing-safe handling of unknown emails, and startup validation requiring an explicit strong JWT secret.
- **Seeded demo data** — services are seeded automatically; demo accounts require explicit passwords, so the project is explorable in under a minute.

## Architecture overview

```
┌──────────────────────┐        /api/* (Vite proxy)      ┌──────────────────────┐
│  Frontend (React)    │ ──────────────────────────────▶ │  Backend (FastAPI)   │
│  Vite + TypeScript   │    JWT in httpOnly cookie       │  SQLAlchemy 2.x      │
│  localhost:5173      │ ◀────────────────────────────── │  localhost:8000      │
└──────────────────────┘                                 └──────────┬───────────┘
                                                                    │
                                                             ┌──────▼───────┐
                                                             │   SQLite     │
                                                             └──────────────┘
```

Design decisions worth noting:

- **Cookie over localStorage** — the JWT lives in an httpOnly cookie, immune to XSS token theft. The Vite dev server proxies `/api/*` to the backend so the cookie stays same-origin and no token handling exists in frontend code at all.
- **Backend-enforced authorization** — frontend route guards are UX only. Every decision (role checks, license checks, data filtering) is made server-side; the client merely renders the result.
- **One source of truth for the license gate** — `License.is_currently_active()` encapsulates the status + expiry rule, and both the access-check endpoint and the "my services" listing use it, so the two can't drift apart.
- **Stateless-ish sessions** — the JWT carries only the user id; role and account status are re-read from the database on every request, so deactivating a user or changing a role takes effect immediately.

## Project structure

```
backend/                       # Python 3.11, FastAPI, SQLAlchemy 2.x
  app/
    main.py                    # app wiring, CORS, lifespan (create tables + seed)
    config.py                  # pydantic-settings, reads backend/.env
    database.py                # engine, session factory, Base
    models.py                  # User / Service / License + is_currently_active()
    schemas.py                 # Pydantic request/response models
    security.py                # bcrypt hashing, JWT encode/decode, dummy_verify
    deps.py                    # get_current_user / require_admin dependencies
    seed.py                    # idempotent seed (services, demo accounts, demo license)
    routers/
      auth.py                  # register / login (rate-limited) / logout / me
      me.py                    # my services, my licenses
      admin.py                 # users, services, licenses, grant, revoke
      access.py                # GET /api/access/check/{service_code}
  tests/                       # pytest suite (12 tests)
  requirements.txt
frontend/                      # React 18, Vite, TypeScript (strict)
  src/
    api.ts                     # typed fetch client + API types
    auth/AuthContext.tsx       # session state, login/register/logout
    components/                # NavBar, ProtectedRoute
    pages/                     # Login, Register, Dashboard, Admin,
                               # ServiceApp (license-gated), AccessDenied
docker-compose.yml             # frontend :5173 + backend :8000 + volume for SQLite
.env.example
```

## Authentication & authorization flow

```
Register/Login                          Every protected request
──────────────                          ───────────────────────
POST /api/auth/login                    Cookie: furven_access_token=<JWT>
  ├─ verify bcrypt hash                   ├─ decode + verify signature/expiry
  ├─ (unknown email? dummy bcrypt         ├─ load user from DB
  │   verify → uniform timing)            ├─ reject if missing/deactivated   → 401
  ├─ too many failures? → 429             └─ admin route? check role         → 403
  └─ Set-Cookie: httpOnly JWT
     (SameSite=Lax, 24h)
```

- Passwords: bcrypt via passlib; minimum 8 characters enforced by the schema.
- Registration always creates a `USER` — the role field cannot be injected (it simply doesn't exist on the request schema).
- Logout clears the cookie. Login failures are throttled: 5 failures per (IP, email) in 5 minutes → HTTP 429.
- `require_admin` wraps `get_current_user`, so every admin endpoint is authenticated *and* role-checked in one dependency.

## License-based access control flow

```
User opens /apps/rpa-monitor
  └─ frontend calls GET /api/access/check/RPA_MONITOR
       ├─ service exists & is_active?          no → denied ("Service not found/disabled")
       ├─ user has a license row?              no → denied ("No license for this service")
       ├─ status REVOKED?                      yes → denied ("License has been revoked")
       ├─ status ACTIVE & not expired?         no → denied ("License is expired")
       └─ allowed → placeholder app renders
```

Rules:

- Only `ACTIVE` licenses grant access; `expires_at` in the past denies access **even if the status is still `ACTIVE`** (expiry is computed at read time, no background job needed).
- One license row per (user, service) — enforced by a unique constraint. Granting again reactivates the row and updates its expiry.
- The same rule object (`License.is_currently_active()`) also filters `GET /api/me/services`, so an expired/revoked service disappears from the dashboard and is denied at the door, consistently.

## Data model (ERD)

```
users                       services                    licenses
─────                       ────────                    ────────
id            PK            id            PK            id          PK
email         unique        code          unique        user_id     FK → users.id
hashed_password             name                        service_id  FK → services.id
full_name                   description                 status      ACTIVE|EXPIRED|REVOKED
role          ADMIN|USER    route_path                  starts_at
is_active                   is_active                   expires_at  nullable
created_at                  created_at                  created_at

users 1 ──── * licenses * ──── 1 services
        (unique per user+service pair)
```

- **users** — account + role. `is_active` allows soft-disabling an account; a disabled user is rejected even with a valid token.
- **services** — the catalog of gated tools. `route_path` maps a service to its frontend route; `is_active` lets an admin take a tool offline for everyone.
- **licenses** — the join table that *is* the authorization model: who may use what, since when, until when, and in what state.

## API endpoints

Interactive Swagger docs at http://localhost:8000/docs when the backend is running.

| Method | Path                                | Auth  | Description                                        |
| ------ | ----------------------------------- | ----- | -------------------------------------------------- |
| POST   | `/api/auth/register`                | —     | Create account (always role USER), sets cookie     |
| POST   | `/api/auth/login`                   | —     | Login, sets httpOnly JWT cookie (rate-limited)     |
| POST   | `/api/auth/logout`                  | —     | Clears the auth cookie                             |
| GET    | `/api/auth/me`                      | user  | Current user profile                               |
| GET    | `/api/me/services`                  | user  | Services the user can access *right now*           |
| GET    | `/api/me/licenses`                  | user  | All of the user's licenses (any status)            |
| GET    | `/api/access/check/{service_code}`  | user  | License gate: `{allowed, reason}`                  |
| GET    | `/api/admin/users`                  | admin | List users                                         |
| GET    | `/api/admin/services`               | admin | List services                                      |
| GET    | `/api/admin/licenses`               | admin | List licenses with user + service embedded         |
| POST   | `/api/admin/licenses/grant`         | admin | Grant (or reactivate) a license, optional expiry   |
| POST   | `/api/admin/licenses/revoke`        | admin | Revoke a license                                   |
| GET    | `/api/health`                       | —     | Health check                                       |

Errors are meaningful JSON: `401` unauthenticated, `403` wrong role, `404` unknown user/service/license, `409` duplicate email, `422` validation, `429` login throttled.

## Local setup

Prerequisites: Python 3.11+, Node 20+.

**Backend** (terminal 1):

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend** (terminal 2):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Tables and seed data are created automatically on first backend startup — no migration step needed for the MVP.

Before starting, copy `.env.example` to `backend/.env` (local backend) or root `.env` (Docker Compose). Generate `JWT_SECRET` with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Supply optional unique `SEED_ADMIN_PASSWORD` / `SEED_USER_PASSWORD` (12–72 characters), if demo accounts are needed. Never commit `.env`.

## Docker setup

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend + Swagger: http://localhost:8000/docs

The SQLite file lives in a named volume (`backend-data`), so data survives container restarts. Set a unique random `JWT_SECRET` in the root `.env` or shell before `docker compose up --build`; missing or short values prevent startup.

## Test accounts

Configure the environment before the first start. Existing databases created by older releases are not automatically modified; rotate the historical demo-account passwords or remove unused demo accounts, and rotate the JWT signing key before deploying. Use a fresh database for local demos only.

| Account | Email               | Password    | Access                    |
| ------- | ------------------- | ----------- | ------------------------- |
| Admin   | `admin@example.com` | `<SEED_ADMIN_PASSWORD>` | Admin dashboard, all APIs |
| User    | `user@example.com`  | `<SEED_USER_PASSWORD>`  | Receipt OCR only          |

## Tests

```bash
cd backend
.venv/bin/python -m pytest        # 12 tests, ~12s
```

The suite runs FastAPI's `TestClient` against a throwaway SQLite file (the dev database is never touched) with a freshly seeded schema per test.

**Scenarios covered:**

| Area | Scenario |
| --- | --- |
| Auth | Admin login succeeds with cookie set; user login succeeds; wrong password and unknown email both fail with 401 and no cookie |
| License gate | User's service list contains exactly Receipt OCR; access check allows `RECEIPT_OCR` and denies `RPA_MONITOR` / `PROMPT_GENERATOR` with a reason |
| Revocation | Admin grants then revokes → user is denied with "License has been revoked" |
| Expiry | A license with `expires_at` in the past is denied ("License is expired") and excluded from the service list, even though its status is still `ACTIVE` |
| Admin authorization | A normal user gets 403 on all five admin endpoints |
| Admin flows | Grant takes effect for the user immediately; revoking the seeded license immediately empties the user's dashboard |

Manual verification also included a Playwright browser run of the full UI flow (login → dashboard → gated pages → admin grant/revoke → re-check) and a `tsc -b && vite build` typecheck gate for the frontend.

## Screenshots

<!-- TODO: add screenshots
![Login](docs/screenshots/login.png)
![User dashboard — only licensed services shown](docs/screenshots/user-dashboard.png)
![Access denied for an unlicensed service](docs/screenshots/access-denied.png)
![Admin — license management](docs/screenshots/admin.png)
-->

*Screenshots to be added: login page, user dashboard (licensed cards only), access-denied page, admin license management.*

## Future roadmap

- Background job to mark past-expiry licenses as `EXPIRED` (currently computed at read time)
- Refresh tokens + short-lived access tokens, with server-side revocation on logout
- Shared rate-limit store (e.g. Redis) to support multi-worker deployments
- Admin UI: user deactivation, service CRUD, license expiry editing
- Per-service usage audit log
- Real services mounted behind the hub (reverse proxy that consults the access check)
- PostgreSQL + Alembic migrations for production deployments

## Limitations

Stated plainly, because this is an MVP:

- **JWTs cannot be revoked server-side before expiry** — logout clears the cookie, but a stolen token stays valid up to 24h. Refresh-token rotation is on the roadmap.
- **The login rate limiter is in-memory and per-process** — it resets on restart and would not coordinate across multiple workers.
- **SQLite, no migrations** — fine for a single-node demo; a real deployment needs PostgreSQL and Alembic.
- **`COOKIE_SECURE=false` by default** for local HTTP development; must be `true` behind HTTPS.
- **CSRF relies on `SameSite=Lax`** — sufficient for this API shape, but dedicated CSRF tokens would be needed if cross-site embedding were ever required.
- **Service pages are placeholders** — their static text ships in the JS bundle. The *decision* to allow access is backend-enforced, but any real service content must be served from authenticated APIs.
- **No email verification, password reset, OAuth, or multi-tenancy** — intentionally out of scope for this MVP.
