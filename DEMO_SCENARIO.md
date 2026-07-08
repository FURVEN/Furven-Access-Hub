# Demo Scenario — Furven Access Hub in 5 Minutes

A scripted walkthrough that shows the core value of the project: **license-based access control that takes effect immediately, enforced by the backend**. Every step below was the basis of the project's E2E verification, so it works as written against a fresh database.

**Demo accounts** (seeded automatically on first run):

| Account | Email               | Password    |
| ------- | ------------------- | ----------- |
| Admin   | `admin@example.com` | `REDACTED_LEGACY_DEMO_PASSWORD` |
| User    | `user@example.com`  | `REDACTED_LEGACY_DEMO_PASSWORD`  |

> Tip: if you have run the demo before and want the original seed state back (user has *only* Receipt OCR), delete the SQLite database (`backend/furven.db`, or `docker compose down -v` for Docker) and restart the backend.

---

## Step 1 — Start the project (~1 min)

```bash
docker compose up --build
```

or, without Docker (two terminals):

```bash
# terminal 1
cd backend && source .venv/bin/activate && uvicorn app.main:app --reload --port 8000
# terminal 2
cd frontend && npm run dev
```

Then open **http://localhost:5173**.

**Expected result:** the login page loads. The backend log shows the seed messages (services + demo accounts created) and — deliberately — a warning that the JWT secret is a development default. Swagger docs are available at http://localhost:8000/docs if you want to show the API surface.

---

## Step 2 — Log in as the normal user

On the login page, sign in with `user@example.com` / `REDACTED_LEGACY_DEMO_PASSWORD`.

**Expected result:** you land on the **Dashboard**. It shows the user's profile (name, email, a `USER` role badge) and — the key point — the **My services** section contains exactly **one card: Receipt OCR**. RPA Monitor and Prompt Generator do not appear at all. The "My licenses" table shows a single `ACTIVE` Receipt OCR license. There is no "Admin" link in the navigation bar.

*Talking point: the service list comes from `GET /api/me/services`, which the backend filters by active license — the frontend never decides what to show.*

---

## Step 3 — Show the user CAN access Receipt OCR

Click the **Receipt OCR** card (or navigate directly to http://localhost:5173/apps/receipt-ocr).

**Expected result:** the Receipt OCR placeholder page renders. Before rendering, the page called `GET /api/access/check/RECEIPT_OCR`, which returned `{"allowed": true, "reason": "Active license"}`.

---

## Step 4 — Show the user CANNOT access RPA Monitor

Navigate directly to **http://localhost:5173/apps/rpa-monitor** (type the URL — this demonstrates that deep links are gated too, not just hidden cards).

**Expected result:** an **Access denied** page with the reason **"No license for this service"** and a button back to the dashboard. The access check returned `{"allowed": false}` — the denial is a backend decision, not a hidden menu item.

*Optional: show the same thing at the API level in another tab via Swagger, or mention that `/apps/prompt-generator` behaves identically.*

---

## Step 5 — Log in as the admin

Click **Logout** in the navigation bar, then sign in with `admin@example.com` / `REDACTED_LEGACY_DEMO_PASSWORD`.

**Expected result:** the dashboard now shows an `ADMIN` role badge and the navigation bar has an extra **Admin** link. (The admin has no service cards — roles and licenses are independent.)

---

## Step 6 — Grant RPA Monitor to the user

Open the **Admin** page. In **Grant a license**, select user `user@example.com (USER)`, service `RPA Monitor`, leave "Expires at" empty, and click **Grant license**.

**Expected result:** a green confirmation — *"Granted RPA Monitor to user@example.com."* — and the **Licenses** table now shows a second row: `user@example.com / RPA Monitor / ACTIVE`, with a **Revoke** button.

*Talking point: granting is idempotent per (user, service) — re-granting later reactivates the same license row instead of creating a duplicate.*

---

## Step 7 — Log back in as the user

Logout, then sign in again with `user@example.com` / `REDACTED_LEGACY_DEMO_PASSWORD`.

**Expected result:** the dashboard now shows **two** service cards: Receipt OCR **and RPA Monitor**. No backend restart, no cache clearing — the grant took effect immediately because access is evaluated per request.

---

## Step 8 — Show RPA Monitor is now accessible

Click the **RPA Monitor** card (same URL that was denied in Step 4).

**Expected result:** the RPA Monitor placeholder page renders normally. The exact URL that returned "Access denied" two minutes ago now loads.

---

## Step 9 — Revoke the license

Logout, sign in as `admin@example.com` again, and open the **Admin** page. In the Licenses table, find the `user@example.com / RPA Monitor` row and click **Revoke**.

**Expected result:** confirmation — *"Revoked RPA Monitor from user@example.com."* — and the row's status badge flips to **REVOKED**. The button changes to **Re-grant** (which would reactivate the same license).

---

## Step 10 — Show access is denied again

Logout, sign in as `user@example.com` one more time, and navigate to http://localhost:5173/apps/rpa-monitor.

**Expected result:** the RPA Monitor card is gone from the dashboard, and the direct URL shows **Access denied** with the reason **"License has been revoked"** — a different, explicit reason than Step 4's "No license for this service". The dashboard's "My licenses" table still lists the RPA Monitor license, now with a `REVOKED` badge, so the user can see *why* they lost access.

---

## Wrap-up points (30 seconds)

- Every allow/deny decision in this demo was made by the backend (`/api/access/check/{code}`); the frontend only renders the result — hiding cards is UX, the gate is the API.
- Licenses with a past `expires_at` are denied the same way with reason *"License is expired"*, even while their status is still `ACTIVE` (no background job needed).
- The 16-test pytest suite (`cd backend && python -m pytest`) covers exactly the flows shown in this demo.
