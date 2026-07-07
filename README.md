# Furven Access Hub

A lightweight **authentication, authorization, and license-based access platform** for small private SaaS tools. Users log in to a single hub and can only open the services they hold an **ACTIVE license** for. Admins grant and revoke service licenses per user.

## Architecture

```
┌──────────────────────┐        /api/* (proxied)        ┌──────────────────────┐
│  Frontend (React)    │ ─────────────────────────────▶ │  Backend (FastAPI)   │
│  Vite + TypeScript   │   JWT in httpOnly cookie       │  SQLAlchemy 2.x      │
│  localhost:5173      │ ◀───────────────────────────── │  localhost:8000      │
└──────────────────────┘                                └──────────┬───────────┘
                                                                   │
                                                            ┌──────▼───────┐
                                                            │   SQLite     │
                                                            └──────────────┘
```

- **Auth**: JWT signed with `JWT_SECRET`, delivered as an `httpOnly` cookie (`furven_access_token`). The frontend never touches the token directly; the Vite dev server proxies `/api/*` to the backend so cookies stay same-origin.
- **Authorization**: two roles — `ADMIN` and `USER`. Admin APIs/pages require the `ADMIN` role.
- **License gate**: every service page calls `GET /api/access/check/{service_code}`; access requires an `ACTIVE`, unexpired license for an active service.

### Data model (ERD)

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

users 1 ── * licenses * ── 1 services   (unique per user+service pair)
```

**License rules**

- Only `ACTIVE` licenses grant access.
- If `expires_at` is set and in the past, access is denied even if status is `ACTIVE`.
- Re-granting an existing license reactivates it instead of creating a duplicate.

## Getting started

### Option 1 — Docker (recommended)

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend + Swagger docs: http://localhost:8000/docs

### Option 2 — Run locally

Backend:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (in another terminal):

```bash
cd frontend
npm install
npm run dev
```

The database schema and seed data are created automatically on first startup.

## Running tests

Backend tests (pytest + FastAPI TestClient, run against a throwaway SQLite database):

```bash
cd backend
.venv/bin/python -m pytest
```

Covers login success/failure, admin-only API protection, the license gate for every seeded service, and revoked/expired license denial.

## Test accounts

| Account | Email               | Password    | Access                     |
| ------- | ------------------- | ----------- | -------------------------- |
| Admin   | `admin@example.com` | `REDACTED_LEGACY_DEMO_PASSWORD` | Admin dashboard, all APIs  |
| User    | `user@example.com`  | `REDACTED_LEGACY_DEMO_PASSWORD`  | Receipt OCR only           |

Try it: log in as `user@example.com` → the dashboard shows only the **Receipt OCR** card, and `/apps/rpa-monitor` shows an access-denied page. Log in as `admin@example.com` → grant/revoke licenses from the Admin page.

## API

Interactive docs: http://localhost:8000/docs

| Method | Path                              | Auth  | Description                                  |
| ------ | --------------------------------- | ----- | -------------------------------------------- |
| POST   | `/api/auth/register`              | —     | Create an account (role: USER), sets cookie  |
| POST   | `/api/auth/login`                 | —     | Log in, sets httpOnly JWT cookie             |
| POST   | `/api/auth/logout`                | —     | Clears the auth cookie                       |
| GET    | `/api/auth/me`                    | user  | Current user profile                         |
| GET    | `/api/me/services`                | user  | Services the user can access right now       |
| GET    | `/api/me/licenses`                | user  | All of the user's licenses (any status)      |
| GET    | `/api/access/check/{service_code}`| user  | License gate for a service                   |
| GET    | `/api/admin/users`                | admin | List users                                   |
| GET    | `/api/admin/services`             | admin | List services                                |
| GET    | `/api/admin/licenses`             | admin | List all licenses with user + service        |
| POST   | `/api/admin/licenses/grant`       | admin | Grant (or reactivate) a license              |
| POST   | `/api/admin/licenses/revoke`      | admin | Revoke a license                             |
| GET    | `/api/health`                     | —     | Health check                                 |

## Project structure

```
backend/
  app/
    main.py        # FastAPI app, CORS, lifespan (create tables + seed)
    config.py      # Pydantic settings (.env)
    database.py    # SQLAlchemy engine/session
    models.py      # User / Service / License
    schemas.py     # Pydantic request/response models
    security.py    # bcrypt hashing, JWT encode/decode
    deps.py        # get_current_user / require_admin dependencies
    seed.py        # idempotent seed data
    routers/       # auth, me, admin, access
  tests/           # pytest suite (auth, admin authorization, license gate)
frontend/
  src/
    api.ts         # typed fetch client
    auth/          # AuthContext (login/logout/me)
    components/    # NavBar, ProtectedRoute
    pages/         # Login, Register, Dashboard, Admin, ServiceApp, AccessDenied
docker-compose.yml
.env.example
```

## Configuration

Copy `.env.example` to `backend/.env` and adjust as needed. Key settings: `DATABASE_URL`, `JWT_SECRET`, `JWT_EXPIRES_MINUTES`, `COOKIE_SECURE`, `CORS_ORIGINS`.

## Roadmap

- License expiry background job (auto-mark `EXPIRED`)
- Per-service usage audit log
- Refresh tokens + shorter access-token lifetime
- Admin: user deactivation and service CRUD from the UI
- Real service apps mounted behind the hub (reverse proxy with license check)
