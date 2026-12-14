# AuthApp

Registration, login, JWT access tokens with rotating refresh tokens, logout (on one or all devices), protected pages, a profile page, role-based access, login rate limiting, email verification and password reset, with emails sent over SMTP through a background queue.

| Layer    | Tech |
|----------|------|
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind CSS, Zustand, react-hook-form + zod, react-hot-toast |
| Backend  | FastAPI, SQLAlchemy 2 (async) + asyncpg, Alembic, Pydantic v2, Argon2 (pwdlib), PyJWT, PgQueuer, aiosmtplib + Jinja2, structlog |
| Database | PostgreSQL |
| Tooling  | uv, pytest + httpx, ruff, ESLint, Docker Compose |

Screenshots of every page, its error states and both emails are in [`Design_for_quick_review/`](Design_for_quick_review/).

---

## Run it locally

### Option A: Docker (one command)

```bash
docker compose up --build
```

Open http://localhost:3000. API docs are at http://localhost:8000/docs. Emails sent by the app appear in Mailpit at http://localhost:8025. To create an admin, see [Admin account](#admin-account).

### Option B: Without Docker (about 5 minutes)

**Prerequisites:** Python 3.12+, [uv](https://docs.astral.sh/uv/), Node.js 20.9+, PostgreSQL 14+.

**1. Backend** (terminal 1)

```bash
cd backend
cp .env.example .env              # then edit DATABASE_URL (user/password) and JWT_SECRET_KEY
createdb auth_db                  # or: psql -c "CREATE DATABASE auth_db;"
uv sync                           # creates .venv and installs dependencies
uv run alembic upgrade head       # creates the tables, including the email queue
uv run uvicorn app.main:app --reload --port 8000
```

**2. Email worker** (terminal 2)

```bash
cd backend
uv run python -m app.worker       # sends queued emails (2 at a time) and runs the hourly cleanup
```

**3. Frontend** (terminal 3)

```bash
cd frontend
cp .env.example .env              # NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1 (the default)
npm install
npm run dev
```

Open **http://localhost:3000**.

### Admin account

```bash
cd backend
uv run python -m app.cli create-admin --email admin@example.com --password Admin1234
# Docker: docker compose exec backend python -m app.cli create-admin --email admin@example.com --password Admin1234
```

This creates a verified admin, or promotes an existing user. Admins see a **Users** page.

### Emails

Emails are HTML (with a plain-text version) built from Jinja2 templates in `backend/app/templates/email/`, and sent over SMTP by the worker. Three ways to run it:

| Setup | What happens |
|---|---|
| `EMAIL_SERVICE_ENABLED=false` (default without Docker) | Nothing is sent. The worker logs the link instead: `[info] mock_email ... link='http://localhost:3000/verify-email?token=...'` |
| Docker Compose | Sent to **Mailpit**, a local inbox for testing. Open http://localhost:8025 to read them |
| A real provider | Set `EMAIL_SERVICE_ENABLED=true` and the `SMTP_*` variables in `backend/.env`. Gmail example: `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USERNAME=you@gmail.com`, `SMTP_PASSWORD=<an app password>`, `EMAIL_FROM=AuthApp <you@gmail.com>` |

See [Email queue](#email-queue) for how sending works.

---

## Environment variables

### Backend (`backend/.env`, see `.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/auth_db` | App database |
| `JWT_SECRET_KEY` | **required**, min 32 chars | Signs access tokens. Generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `JWT_ALGORITHM` | `HS256` | |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Access token lifetime. Kept short to limit how long a stolen token works |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS` | `24` | |
| `PASSWORD_RESET_TOKEN_EXPIRE_MINUTES` | `30` | |
| `BLOCK_DISPOSABLE_EMAILS` | `true` | Reject placeholder and disposable addresses at sign-up. `false` in `.env.example` and Docker, so test accounts can use any address |
| `LOGIN_MAX_FAILED_ATTEMPTS` | `5` | Failed logins allowed per email + IP within the window |
| `LOGIN_MAX_FAILED_ATTEMPTS_PER_ACCOUNT` | `20` | Failed logins allowed per email across all IPs |
| `LOGIN_ATTEMPT_WINDOW_MINUTES` | `15` | Rate-limit window |
| `COOKIE_SECURE` | `false` | Set `true` in production (HTTPS) |
| `COOKIE_DOMAIN` | unset | Leave unset locally. In production, set the parent domain (e.g. `.example.com`) when the app and API are on different subdomains |
| `FRONTEND_URL` | `http://localhost:3000` | Used to build the links in emails |
| `LOG_LEVEL` | `INFO` | `DEBUG` also logs every token refresh and health check |
| `LOG_JSON` | `false` | `true` in production: one JSON object per line, for log tools |
| `EMAIL_LINK_COOLDOWN_SECONDS` | `60` | Minimum time between two verification or reset emails to the same user |
| `EMAIL_WORKER_CONCURRENCY` | `2` | Emails sent at the same time, across all workers |
| `EMAIL_MAX_ATTEMPTS` | `5` | Delivery attempts before a failed email is held for inspection |
| `EMAIL_SERVICE_ENABLED` | `false` | `false`: emails are mocked and the worker logs the link. `true`: sent through the SMTP server below |
| `SMTP_HOST` | empty | SMTP server. Required when `EMAIL_SERVICE_ENABLED=true` |
| `SMTP_PORT` | `587` | `587` for STARTTLS, `465` for SSL, `1025` for Mailpit |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | empty | SMTP login, if the server needs one |
| `SMTP_USE_TLS` | `true` | Upgrade the connection with STARTTLS (port 587) |
| `SMTP_USE_SSL` | `false` | Use TLS from the start (port 465) |
| `EMAIL_FROM` | `AuthApp <no-reply@example.com>` | Sender shown to the user |
| `CLEANUP_SCHEDULE` | `0 * * * *` | Cron schedule for deleting expired tokens and old login attempts (hourly) |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | **Required:** the exact origins allowed to call the API with cookies. The frontend calls the API directly |
| `TEST_DATABASE_URL` | `.../auth_db_test` | Test database. Created automatically by the test suite |

### Frontend (`frontend/.env`)

| Variable | Default | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | API base URL the browser calls. Inlined at build time. Open the app and API on the same host name (`localhost` with `localhost`, not `127.0.0.1`) |
| `SITE_URL` | `http://localhost:3000` | Public address of the app, used for the links in `sitemap.xml` and `robots.txt`. Read at build time |

---

## Tests and linting

```bash
cd backend
uv run pytest            # runs against a real PostgreSQL test DB (created automatically)
uv run ruff check . && uv run ruff format --check .

cd frontend
npm run lint
npx tsc --noEmit
```

The backend tests cover real auth scenarios through the HTTP API:

| Test | Checks |
|---|---|
| Register | Password is stored as an Argon2 hash and never returned. A duplicate email (any case) returns 409. Bad input, including disposable or test email domains, returns 422 with friendly per-field messages |
| Login | Both tokens are set as httpOnly cookies and never in the body. A wrong password and an unknown email give the same 401 |
| Protected endpoint | 401 without a session |
| Refresh rotation | Every refresh issues a new token. Reusing an old token right away (two tabs) is refused safely. Reusing it later logs the user out on every device (theft detection) |
| Logout | The refresh token is revoked and can't be used again |
| Multiple devices | Two devices refresh independently, and logging out on one leaves the other logged in. "Log out of all devices" signs out both |
| Rate limiting | 429 with `Retry-After` after repeated failures, including when the attacker spreads attempts over many IPs |
| Roles | 403 for normal users on admin endpoints, 200 for admins |
| Email verification | Unverified users get 403 on restricted actions. Tokens are single-use |
| Logging | Every response has an `X-Request-ID`. Refresh-token reuse is logged as a warning with the request ID and IP. Passwords never reach the logs |
| Email cooldown | One verification or reset email per user per minute. Forgot-password stays silent instead of returning 429, so it can't reveal accounts |
| Password reset | No account enumeration. The new password works and every existing session is logged out |
| Email queue | Registering queues the email and returns at once. A rolled-back transaction leaves no job. The worker sends at most 2 emails at a time |
| Email delivery | Templates render HTML and text and escape user input. SMTP uses the settings from `.env`. A failed send raises, so the queue retries |
| Cleanup | Only expired tokens and old login attempts are deleted; live sessions are kept |
| Sessions | Each device is listed with its browser, IP and last activity. Logging out one device ends only that session, and its next refresh isn't mistaken for theft. After "log out of all devices" or a password reset, unexpired access tokens are rejected too |

---

## API

All endpoints are under `/api/v1`. The full interactive spec is at **`/docs`** (Swagger). Logging in there sets the cookies, so you can try the protected endpoints straight away.

| Method | Path | Auth | Success | Errors |
|---|---|---|---|---|
| POST | `/auth/register` | none | 201 | 409, 422 |
| POST | `/auth/login` | none | 200 + cookies | 401, 422, 429 |
| POST | `/auth/refresh` | refresh cookie | 200 + new cookies | 401 |
| POST | `/auth/logout` | refresh cookie | 200, cookies cleared | none |
| POST | `/auth/logout-all` | user | 200, every session revoked, cookies cleared | 401 |
| GET | `/auth/sessions` | user | 200, devices where the user is logged in | 401 |
| DELETE | `/auth/sessions/{id}` | user | 200, that device logged out | 401, 404 |
| POST | `/auth/verify-email` | none (token) | 200 | 400, 422 |
| POST | `/auth/resend-verification` | user | 200 | 400, 401 |
| POST | `/auth/forgot-password` | none | 200 (always) | 422 |
| POST | `/auth/reset-password` | none (token) | 200 | 400, 422 |
| GET | `/users/me` | user | 200 | 401 |
| PATCH | `/users/me` | verified user | 200 | 401, 403, 422 |
| GET | `/admin/users?page=&page_size=` | admin | 200 | 401, 403, 422 |
| GET | `/health` | none | 200 | none |

**Every response has the same shape**, and every message is written to be shown to the user as-is:

```jsonc
// success
{ "message": "Welcome back, Jane!", "data": { "id": "...", "name": "Jane", ... } }

// error: `code` is stable for frontend logic; `errors` lists per-field problems (422)
{ "message": "Some fields need your attention. Please check them and try again.",
  "code": "validation_error",
  "errors": [{ "field": "email", "message": "Please enter a valid email address." }] }
```

An unexpected exception is logged and returns a 500 with "Something went wrong on our side…". Stack traces never reach the client.

---

## Architecture

```
backend/app
├── api/                 # HTTP layer: the only place that knows about FastAPI
│   ├── routes/          # auth.py, users.py, admin.py: thin handlers
│   ├── schemas/         # Pydantic request/response models and validated field types
│   ├── deps.py          # dependency wiring + access control (current user / verified / admin)
│   ├── cookies.py       # set/clear httpOnly auth cookies
│   ├── middleware.py    # request ID + one log line per request
│   └── error_handlers.py  # every error → { message, code, errors }
├── services/            # business rules: auth, users, email (queue, SMTP, Jinja2), cleanup
├── templates/email/     # Jinja2 email templates: base layout + HTML and text per email
├── repositories/        # all SQL queries, one class per table
├── models/              # SQLAlchemy models (all with created_at / updated_at)
├── core/                # config, security (hashing, JWT, token hashing), app errors, logging
├── db/                  # engine/session, declarative base
├── worker.py            # background worker (PgQueuer): emails + scheduled cleanup
└── cli.py               # create-admin and cleanup commands
backend/alembic/         # migrations
backend/schema.sql       # the same schema as plain SQL

frontend/src
├── config/ENV.ts        # the only place that reads process.env (enforced by ESLint)
├── proxy.ts             # route guard (Next 16's name for middleware)
├── app/(auth)/          # login, register, forgot-password, reset-password, verify-email
├── app/(protected)/     # dashboard, profile, admin/users (layout = auth guard)
├── lib/api/client.ts    # fetch wrapper: silent token refresh + ApiError
├── lib/api/endpoints.ts # typed API functions
├── lib/validation.ts    # zod schemas (same rules and messages as the backend)
├── lib/notify.ts        # toasts + mapping backend field errors onto form fields
├── store/auth-store.ts  # Zustand: current user + auth status (never tokens)
└── components/          # ProtectedShell, Navbar, FormField, Button, ...
```

Dependencies point inwards: **routes → services → repositories → models**. Services raise `AppError` subclasses that carry a message, a code and an HTTP status. One handler turns them into responses, so no route has try/except blocks.

**Database tables:** `users`, `refresh_tokens`, `one_time_tokens` (verification and reset links), `login_attempts`. All have `created_at` and `updated_at`.

---

## Design notes

**Both tokens in httpOnly cookies, nothing in localStorage.**
- JavaScript can't read either token, so an XSS bug can't steal them.
- The access token cookie lives 15 minutes and the refresh token cookie 7 days.

**The frontend calls FastAPI directly.** There's no Next.js proxy in between: `lib/api/client.ts` sends every request to `NEXT_PUBLIC_API_URL`.
- Every `fetch` uses `credentials: "include"`, so the browser sends and stores the auth cookies on these cross-origin requests.
- FastAPI's CORS middleware allows credentials only for the origins in `CORS_ORIGINS`. Any other website's JavaScript gets blocked by the browser.
- **Cookies ignore ports.** A cookie set by `localhost:8000` is also sent to `localhost:3000`, which is how the route guard (`proxy.ts`) can see the session. The two count as the same *site*, so `SameSite=Lax` cookies flow normally.
- **In production**, serve the app and the API from subdomains of one domain (`app.example.com` and `api.example.com`) and set `COOKIE_DOMAIN=.example.com`. Both stay "same-site", so nothing else changes.
- **CSRF protection:** `SameSite=Lax` stops cookies from being sent on form posts from other sites. Requests with a JSON body trigger a CORS preflight, which unknown origins fail.

**Access tokens last 15 minutes.** A short lifetime limits how long a stolen one is useful. The cost is one silent refresh call every 15 minutes.
- **Cut-off time:** "log out of all devices", a password reset and detected theft set `tokens_valid_after` on the user. Any access token issued before it is rejected at once, instead of staying valid until it expires.
- A normal logout on one device doesn't set it, so the user's other devices are unaffected.

**The refresh token is a random string, stored hashed.** It doesn't need to be a JWT, because the server always looks it up in the database anyway. Only its SHA-256 hash is stored, so a database leak doesn't hand out working sessions.
- **Rotation:** every refresh revokes the old token and issues a new one in the same family.
- **Reuse detection:** if an old token is presented again later, it was probably stolen. **Every session of that user is revoked**, on all devices, so the attacker loses access along with any other copy.
- **Revoke, not delete:** old tokens stay in the table with `revoked_at` and a reason (`rotated`, `logout`, `logged_out_remotely`, `logout_all`, `password_reset`, `token_reuse`). If they were deleted, a reused token would look like an unknown token and the theft would go unnoticed.
- Only a reused **rotated** token counts as theft. A device that was logged out, from itself or from another device, just gets a 401.
- **Grace period:** reuse within 30 seconds is treated as two tabs refreshing at once. The request is refused, but the session stays alive and the client simply retries.

**Multiple devices are supported.** Each login starts its own token **family**, and each family has one active token, so one family means one device.
- Every device refreshes and rotates its own tokens without affecting the others.
- **Logout** revokes only that device's family, so the user's other devices stay logged in.
- Each family stores the browser (User-Agent), IP and last use. The profile page lists them as "Chrome on Windows" and so on, with a log out button per device and one for all devices.

**Silent refresh on the frontend.**
- `lib/api/client.ts` handles any 401 by calling `/auth/refresh` once, shared by all requests waiting at that moment, and then retrying.
- If the refresh fails, the store signs out and the protected layout redirects to `/login?next=…`.

**Route protection in two layers.** `proxy.ts` redirects before the page renders; it only checks that the refresh cookie exists. `ProtectedShell` (the protected layout) loads the user and handles expiry. `AdminGuard` handles roles. The backend enforces everything again: 401 without a valid session, 403 for the wrong role or an unverified email.

**Unverified users** can log in and view their dashboard and profile, but can't edit their profile or use admin features until they verify. A banner with a "Resend link" button reminds them.

**Rate limiting is stored in PostgreSQL, not memory or Redis.** It works with several workers and needs no extra infrastructure.
- Failed logins are counted per **email + IP** (5 by default) and per **email across all IPs** (20 by default).
- The second limit matters because `X-Forwarded-For` can be faked, so a per-IP limit alone can be bypassed.
- A successful login clears that IP's counter. Someone could still lock an account for 15 minutes by failing on purpose; a CAPTCHA would be the next step.

<a id="email-queue"></a>
**Emails go through a queue in PostgreSQL ([PgQueuer](https://github.com/janbjorge/pgqueuer)), not Redis.**
- The API never sends email. It inserts a job row and responds straight away (fire-and-forget).
- The job is inserted in the same transaction as the token it links to. If the request fails and rolls back, no email goes out, and a committed token always has its email queued.
- A separate worker (`python -m app.worker`) picks up jobs through `LISTEN/NOTIFY` and `SELECT ... FOR UPDATE SKIP LOCKED`. It sends at most **2 emails at the same time**. The limit is enforced in the database, so it holds even with several worker processes.
- A failed send is retried with exponential backoff, up to 5 attempts. After that the job is kept (not deleted) so it can be inspected and requeued with PgQueuer's `pgq` CLI.
- The initial migration also creates the queue tables. Alembic's autogenerate ignores them because they aren't app models.

**Structured logging with structlog.** Events are logged as key-value fields, not sentences, so they can be searched and alerted on.
- In development the output is readable and coloured. With `LOG_JSON=true` every line is one JSON object, ready for Datadog, Loki or CloudWatch.
- Library logs (uvicorn, SQLAlchemy, PgQueuer) go through the same pipeline, so everything has one format.
- A middleware gives every request an ID (or keeps the one a proxy sent), returns it as `X-Request-ID` and adds it, with the client IP and user ID, to every line logged during that request.
- Security events (`login_failed`, `login_rate_limited`, `refresh_token_reused`) are warnings; audit events such as `login_succeeded` are info.
- Passwords, tokens and cookies are never logged. The one exception is the email link when SMTP isn't configured, since the log is then the only way to get it.

**Other security details:**
- Passwords are hashed with Argon2id.
- Logging in with an unknown email still runs a password hash, so response timing doesn't reveal which emails exist.
- Reset and verification links are single-use and expire. Issuing a new one cancels the previous ones.
- Post-login redirects only accept same-site paths, which prevents open redirects.
- Registration can reject well-known placeholder and disposable email domains (`example.com`, `mailinator.com`, ...) with `BLOCK_DISPOSABLE_EMAILS=true`. The list is in `core/email_blocklist.py`.

**Validation on both sides.** Zod on the frontend gives instant feedback under each field while the user types. Pydantic on the backend is the real authority. Both use the same rules and the same wording, so the user sees consistent messages. When the backend does return field errors, they appear under the matching fields and as a toast.