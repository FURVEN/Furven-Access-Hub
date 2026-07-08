# Furven Access Hub

[![CI](https://github.com/FURVEN/Furven-Access-Hub/actions/workflows/ci.yml/badge.svg)](https://github.com/FURVEN/Furven-Access-Hub/actions/workflows/ci.yml)

**A lightweight authentication, authorization, and license hub for small AI/RPA automation services.**

> **Portfolio MVP** — this project is deliberately small and honest about it. It is the access-control foundation for a planned family of personal automation tools (receipt OCR, RPA monitoring, prompt generation): the login, the roles, and the per-user service licenses are real and tested; the services behind the gate are placeholders until those tools are built. It is not production-ready (see [Current limitations](#current-limitations)).

---

## Table of contents

- [Problem statement](#problem-statement)
- [Target users](#target-users)
- [Core features](#core-features)
- [Tech stack](#tech-stack)
- [Architecture overview](#architecture-overview)
- [Data model (ERD)](#data-model-erd)
- [Authentication flow](#authentication-flow)
- [License-based authorization flow](#license-based-authorization-flow)
- [Backend API](#backend-api)
- [Frontend routes](#frontend-routes)
- [Test accounts](#test-accounts)
- [Local setup](#local-setup)
- [Docker setup](#docker-setup)
- [Running tests](#running-tests)
- [Demo scenario](#demo-scenario)
- [Current limitations](#current-limitations)
- [Future roadmap](#future-roadmap)
- [Portfolio positioning](#portfolio-positioning)

---

## Problem statement

Small AI/RPA automation tools tend to multiply: an OCR utility here, a bot-monitoring dashboard there, a prompt library next month. Each one ends up reimplementing login, sessions, and "is this user allowed in?" — usually as scattered if-statements that drift apart over time.

Furven Access Hub centralizes that concern once: **one login, one user store, and a per-user, per-service license** that decides which tools a user can open. The tools themselves stay thin — they ask the hub a single question: *"does this user hold an active license for me?"*

## Target users

- **Solo developers / small teams** running a handful of private automation tools who want one gate in front of all of them.
- **Admins** (tool owners) who need to grant or revoke a person's access to a specific tool without touching code or restarting anything.
- **End users** who want a single dashboard showing exactly the tools they can use — and a clear reason when they can't.

## Core features

- **Authentication** — register / login / logout; bcrypt-hashed passwords; JWT session in an **httpOnly cookie** (never readable by frontend JavaScript).
- **Role-based authorization** — `ADMIN` and `USER`; admin APIs and pages enforced server-side, not just hidden in the UI.
- **License-based access control** — access requires an `ACTIVE`, unexpired license for an active service; `REVOKED`, expired, and disabled-service cases are each denied with an explicit reason.
- **User dashboard** — profile, cards for accessible services, license history with status badges, clear empty state.
- **Admin dashboard** — user/service/license tables, grant with optional expiry, one-click revoke; re-granting reactivates the existing license instead of duplicating it.
- **Auth hardening** — login rate limiting per (IP, email), timing-safe handling of unknown emails, startup warning on default JWT secrets, server-side logging of auth/authorization events.
- **Seeded demo data** — services and demo accounts created automatically on first run; explorable in under a minute.

## Tech stack

| Layer | Choice | Notes |
| --- | --- | --- |
| Backend | Python 3.11, FastAPI | typed endpoints, Pydantic v2 schemas, Swagger out of the box |
| ORM / DB | SQLAlchemy 2.x, SQLite | `Mapped`/`mapped_column` typed models; SQLite for zero-setup local dev |
| Auth | PyJWT + passlib(bcrypt) | JWT in httpOnly cookie, `SameSite=Lax` |
| Frontend | React 18, TypeScript (strict), Vite | typed API client, context-based session state |
| Routing | react-router v6 | route guards for UX; enforcement stays server-side |
| Tests | pytest + FastAPI TestClient | 16 tests against an isolated throwaway database |
| Packaging | Docker Compose | one command brings up both services |

## Architecture overview

```mermaid
flowchart LR
    subgraph Browser
        UI[React SPA<br/>:5173]
    end
    subgraph Server
        API[FastAPI<br/>:8000]
        DB[(SQLite)]
    end
    UI -- "/api/* via Vite proxy<br/>JWT in httpOnly cookie" --> API
    API --> DB
    API -. "Set-Cookie (httpOnly, SameSite=Lax)" .-> UI
```

Design decisions worth asking me about:

- **Cookie over localStorage** — the JWT is invisible to JavaScript, so an XSS bug can't exfiltrate the session token. The Vite proxy keeps API calls same-origin, so the frontend contains zero token-handling code.
- **Backend-enforced authorization** — frontend route guards are UX sugar. Every real decision (role check, license check, data filtering) happens in FastAPI dependencies; the documented attack scenarios are in [docs/SECURITY_NOTES.md](docs/SECURITY_NOTES.md).
- **One source of truth for the license gate** — `License.is_currently_active()` encapsulates the status + expiry rule; both the access-check endpoint and the services listing call it, so they can never disagree.
- **Fresh state per request** — the JWT carries only the user id; role and `is_active` are re-read from the DB every request, so revoking, deactivating, or demoting takes effect immediately.

## Data model (ERD)

```mermaid
erDiagram
    USERS ||--o{ LICENSES : holds
    SERVICES ||--o{ LICENSES : "gated by"

    USERS {
        int id PK
        string email UK
        string hashed_password
        string full_name
        enum role "ADMIN | USER"
        bool is_active
        datetime created_at
    }
    SERVICES {
        int id PK
        string code UK "e.g. RECEIPT_OCR"
        string name
        string description
        string route_path "frontend route"
        bool is_active
        datetime created_at
    }
    LICENSES {
        int id PK
        int user_id FK
        int service_id FK
        enum status "ACTIVE | EXPIRED | REVOKED"
        datetime starts_at
        datetime expires_at "nullable"
        datetime created_at
    }
```

- One license row per (user, service), enforced by a unique constraint — re-granting reactivates the row.
- `licenses` **is** the authorization model: who may use what, since when, until when, in what state.
- `services.is_active` lets an admin take a tool offline for everyone, overriding individual licenses.

## Authentication flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant D as SQLite

    B->>A: POST /api/auth/login {email, password}
    A->>A: throttle check (5 fails / 5 min per IP+email)
    A->>D: load user by email
    A->>A: bcrypt verify (dummy verify if no user - uniform timing)
    A-->>B: 200 + Set-Cookie: furven_access_token (httpOnly, SameSite=Lax, 24h)

    Note over B,A: every protected request afterwards
    B->>A: GET /api/... (cookie sent automatically)
    A->>A: verify JWT signature + expiry
    A->>D: re-load user (must exist and be active)
    A->>A: admin route? require role ADMIN
    A-->>B: 200, or 401/403 with a clear detail message
```

Logout clears the cookie (`Max-Age=0`); the next request is a 401. Registration always creates a `USER` — the request schema has no role field, so role escalation via the payload is impossible.

## License-based authorization flow

```mermaid
flowchart TD
    S[User opens /apps/rpa-monitor] --> C[GET /api/access/check/RPA_MONITOR]
    C --> Q1{service exists<br/>and is_active?}
    Q1 -- no --> D1[denied: Service not found / disabled]
    Q1 -- yes --> Q2{license row for<br/>this user+service?}
    Q2 -- no --> D2[denied: No license for this service]
    Q2 -- yes --> Q3{status REVOKED?}
    Q3 -- yes --> D3[denied: License has been revoked]
    Q3 -- no --> Q4{ACTIVE and<br/>not past expires_at?}
    Q4 -- no --> D4[denied: License is expired]
    Q4 -- yes --> OK[allowed - service page renders]
```

Expiry is computed at read time — a license with `expires_at` in the past is denied **even while its status column still says `ACTIVE`**, so no background job is required for correctness. The same rule filters `GET /api/me/services`, so a service the user can't enter never shows up as a card either.

## Backend API

Interactive Swagger docs at http://localhost:8000/docs.

| Method | Path                                | Auth  | Description                                       |
| ------ | ----------------------------------- | ----- | ------------------------------------------------- |
| POST   | `/api/auth/register`                | —     | Create account (always role USER), sets cookie    |
| POST   | `/api/auth/login`                   | —     | Login, sets httpOnly JWT cookie (rate-limited)    |
| POST   | `/api/auth/logout`                  | —     | Clears the auth cookie                            |
| GET    | `/api/auth/me`                      | user  | Current user profile                              |
| GET    | `/api/me/services`                  | user  | Services the user can access *right now*          |
| GET    | `/api/me/licenses`                  | user  | All of the user's own licenses (any status)       |
| GET    | `/api/access/check/{service_code}`  | user  | License gate: `{allowed, reason}`                 |
| GET    | `/api/admin/users`                  | admin | List users                                        |
| GET    | `/api/admin/services`               | admin | List services                                     |
| GET    | `/api/admin/licenses`               | admin | List licenses with user + service embedded        |
| POST   | `/api/admin/licenses/grant`         | admin | Grant (or reactivate) a license, optional expiry  |
| POST   | `/api/admin/licenses/revoke`        | admin | Revoke a license                                  |
| GET    | `/api/health`                       | —     | Health check                                      |

Error responses are meaningful JSON: `401` unauthenticated (with what to do), `403` wrong role, `404` naming the missing id, `409` duplicate email, `422` validation, `429` login throttled.

## Frontend routes

| Route | Guard | Page |
| --- | --- | --- |
| `/` | — | Redirects to `/dashboard` or `/login` |
| `/login` | — | Login form |
| `/register` | — | Registration form |
| `/dashboard` | login | Profile, licensed-service cards, license history |
| `/admin` | login + ADMIN | User/service/license tables, grant & revoke |
| `/apps/receipt-ocr` | login + license check | Receipt OCR placeholder (gated by `RECEIPT_OCR`) |
| `/apps/rpa-monitor` | login + license check | RPA Monitor placeholder (gated by `RPA_MONITOR`) |
| `/apps/prompt-generator` | login + license check | Prompt Generator placeholder (gated by `PROMPT_GENERATOR`) |
| `/access-denied` | — | Shown when a role guard fails |
| `*` | — | Redirects home |

Each `/apps/*` page calls the backend access check before rendering; a denial shows the reason returned by the API. Deep links are gated the same way as dashboard cards.

## Test accounts

Seeded automatically on first run:

| Account | Email               | Password    | Access                    |
| ------- | ------------------- | ----------- | ------------------------- |
| Admin   | `admin@example.com` | `REDACTED_LEGACY_DEMO_PASSWORD` | Admin dashboard, all APIs |
| User    | `user@example.com`  | `REDACTED_LEGACY_DEMO_PASSWORD`  | Receipt OCR only          |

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

Open http://localhost:5173. Tables and seed data are created automatically on first backend startup — no migration step for the MVP. Optional: copy `.env.example` to `backend/.env` to override the database path, JWT secret, cookie security, or CORS origins.

## Docker setup

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend + Swagger: http://localhost:8000/docs

The SQLite file lives in a named volume (`backend-data`), so data survives restarts. Set a real secret via `JWT_SECRET=... docker compose up --build` — a known dev default triggers a startup warning.

## Running tests

```bash
cd backend
pip install -r requirements-dev.txt   # runtime deps + pytest/httpx
.venv/bin/python -m pytest            # 16 tests, ~18s
```

The same suite and the frontend build run in GitHub Actions on every push and pull request (`.github/workflows/ci.yml`).

The suite runs FastAPI's `TestClient` against a throwaway SQLite file (the dev database is never touched) with a freshly seeded schema per test. It covers: login success (admin/user) and failure, current-user retrieval and its unauthenticated 401, admin-only enforcement on all five admin endpoints, admin read access, the license gate for every seeded service, unknown-service denial, revoked and expired license denial, and the grant/revoke flows end to end.

Frontend typecheck + production build:

```bash
cd frontend && npm run build
```

## Demo scenario

A scripted 5-minute walkthrough — seeded user sees only Receipt OCR, a deep link to RPA Monitor is denied, the admin grants access and the same URL loads, then a revoke locks it again with a distinct reason — lives in [DEMO_SCENARIO.md](DEMO_SCENARIO.md), with expected results for every step.

New to web development? A beginner-friendly Korean walkthrough of the whole system — analogies, diagrams, and a file-by-file reading path — is in [docs/LEARNING_GUIDE.md](docs/LEARNING_GUIDE.md).

## Current limitations

Stated plainly, because this is an MVP:

- **JWTs cannot be revoked server-side before expiry** — logout clears the cookie, but a stolen token stays valid up to 24h. Refresh-token rotation is on the roadmap.
- **The login rate limiter is in-memory and per-process** — resets on restart; would not coordinate across multiple workers.
- **SQLite, no migrations** — right for a single-node demo; a real deployment needs PostgreSQL and Alembic.
- **`COOKIE_SECURE=false` by default** for local HTTP; must be `true` behind HTTPS.
- **CSRF relies on `SameSite=Lax`** — sufficient for this API shape; dedicated CSRF tokens would be needed for cross-site embedding.
- **The three services are placeholders** — their static text ships in the JS bundle. The *decision* to allow access is backend-enforced and tested; real service content must be served from authenticated APIs when the tools are built.
- **No email verification, password reset, OAuth, or multi-tenancy** — intentionally out of scope.

## Future roadmap

- Build the real services behind the gate: **receipt OCR**, **RPA run monitoring**, **prompt generation** — each consuming the hub's access check.
- Refresh tokens + short-lived access tokens with server-side revocation.
- Background job to mark past-expiry licenses `EXPIRED` (currently computed at read time).
- Shared rate-limit store (e.g. Redis) for multi-worker deployments.
- Admin UI: user deactivation, service CRUD, license expiry editing.
- Per-service usage audit log.
- PostgreSQL + Alembic for production deployments.

## Portfolio positioning

This repository is the **foundation layer** of a personal automation platform: a lightweight authentication, authorization, and license hub that future OCR, RPA-monitoring, and prompt-generation services will plug into. I built it to demonstrate, in a codebase small enough to read in one sitting:

- how I model authorization as **data** (the `licenses` table) rather than scattered conditionals;
- how I keep security decisions **server-side** and verify that with attack-style tests (16 pytest cases plus a documented [authorization review](docs/SECURITY_NOTES.md));
- how I handle the unglamorous edges — expiry vs. status, re-granting, deactivated accounts, rate limiting, timing-safe login — that distinguish a working auth system from a login form;
- and how I document honestly: what works is tested, what's missing is listed, and nothing here claims to be production-ready.

If you're reviewing this as a recruiter or interviewer: the fastest path is `docker compose up --build`, the [demo scenario](DEMO_SCENARIO.md), and then `backend/app/deps.py`, `backend/app/models.py`, and `backend/tests/` for the code that matters.
