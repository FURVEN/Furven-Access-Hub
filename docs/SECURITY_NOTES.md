# Security & Authorization Notes

This document records the authorization model and the specific access-control
scenarios that are enforced by the **backend**. It reflects a strict review in
which each scenario below was exercised against a running server (not just read
from the code). No authorization bypass was found; no code change was required.

Scope: this is a portfolio MVP. See [Limitations](../README.md#limitations) for
accepted risks (in-memory rate limiter, no server-side JWT revocation before
expiry, SQLite, etc.). This document covers authorization *correctness*, not
those operational limits.

## Model in one paragraph

Every protected route depends on `get_current_user` (`app/deps.py`), which reads
the JWT from the `furven_access_token` httpOnly cookie, verifies its signature
and expiry, and re-loads the user from the database on every request. Admin
routes additionally depend on `require_admin`. The license gate lives in a single
place — `License.is_currently_active()` (`app/models.py`) — and every access
decision (`/api/access/check/{code}` and the `/api/me/services` listing) goes
through it, so they cannot disagree. Frontend route guards exist only for UX; the
browser is never trusted to make an authorization decision.

## Verified protected scenarios

| # | Attack / scenario | Enforced result | Where enforced |
|---|-------------------|-----------------|----------------|
| 1 | Unauthenticated request to any protected API (`/api/auth/me`, `/api/me/*`, `/api/access/check/*`, `/api/admin/*`) | **401** | `get_current_user` |
| 2 | Normal user calls admin read APIs (`/api/admin/users`, `/services`, `/licenses`) | **403** | `require_admin` |
| 3 | Normal user calls admin write APIs (`/api/admin/licenses/grant`, `/revoke`) | **403** | `require_admin` |
| 4 | Normal user opens the admin page (`/admin`) | Redirected to access-denied; and the underlying admin APIs return **403** regardless | `ProtectedRoute` (UX) + `require_admin` (enforced) |
| 5 | Service access with **no license** (RPA Monitor, Prompt Generator) | `allowed: false`, reason "No license for this service" | `check_access` |
| 6 | Direct URL to `/apps/rpa-monitor` / `/apps/prompt-generator` without a license | Access-denied page; the page's `GET /api/access/check/{code}` returns `allowed: false` | backend access check |
| 7 | **Revoked** license | `allowed: false`, reason "License has been revoked" | `check_access` |
| 8 | **Expired** license (`expires_at` in the past, even while status is ACTIVE) | `allowed: false`, reason "License is expired"; also removed from `/api/me/services` | `License.is_currently_active()` |
| 9 | **Inactive** service (`is_active = false`) even with a valid ACTIVE license | `allowed: false`, reason "Service is disabled"; also removed from `/api/me/services` | `check_access` / `/api/me/services` |
| 10 | User tries to read or modify **another user's** licenses | Not possible: `/api/me/licenses` is filtered to the caller's own `user_id`; no non-admin endpoint accepts a target `user_id`; grant/revoke are admin-only | `me.py`, `admin.py` |
| 11 | Frontend guard relied on without a backend check | Not possible: every gated page calls the backend access check, and all data/mutations are behind `get_current_user` / `require_admin` | backend dependencies |
| 12 | Logout leaving the session usable | Logout clears the cookie (`Max-Age=0`, empty value); a follow-up `/api/auth/me` returns **401** | `logout` |

### Additional hardening confirmed

- **Token forgery** — a tampered signature or `alg:none` token is rejected (401);
  the decoder pins HS256.
- **Privilege escalation via registration** — the register schema has no `role`
  field, so `{"role": "ADMIN"}` in the body is ignored; new accounts are always
  `USER`.
- **Deactivated accounts** — a user flipped to `is_active = false` is rejected on
  the next request even with an otherwise-valid, unexpired token.
- **Login abuse** — repeated failures for an (IP, email) are throttled to 5 per
  5 minutes (429); unknown emails run a dummy bcrypt verify so response timing
  does not reveal whether an account exists.
- **CORS** — credentials are allowed only for configured origins; a request from
  an unlisted origin receives no `Access-Control-Allow-Origin` header.
- **Cookie flags** — `HttpOnly`, `SameSite=Lax`, `Path=/`; set `COOKIE_SECURE=true`
  behind HTTPS.

## How to re-verify

```bash
cd backend && .venv/bin/python -m pytest        # 12 tests cover the auth/admin/license paths
```

The pytest suite asserts scenarios 1–3, 5, 7, 8, and the grant/revoke flows.
Scenarios 6 and 11 (direct-URL / frontend-vs-backend) were additionally verified
with a browser E2E run; scenario 9 (inactive service) was verified by disabling a
service and re-checking access.
