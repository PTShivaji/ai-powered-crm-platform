# Nimbus CRM — AI-Powered Customer Relationship Management

A full-stack CRM for managing customers, leads, a visual sales pipeline, activities and follow-ups. It includes AI-generated customer insights and a document-grounded FAQ assistant.

**Stack:** React 19 · TypeScript · Vite · Tailwind CSS 4 · React Router · Axios · Recharts — FastAPI · Pydantic 2 · SQLAlchemy 2 · PostgreSQL 16 — Anthropic Claude (optional) — Docker Compose · Pytest · GitHub Actions

```
docker compose up --build      # then open http://localhost:3000
```

Demo logins (password `Password123!`): `admin@nimbuscrm.dev` · `manager@nimbuscrm.dev` · `rep@nimbuscrm.dev`

---

## Features

| Module | What it does |
|---|---|
| **Dashboard** | KPI cards (customers, leads, active opportunities, won/lost deals, conversion rate, win rate, overdue activities), monthly won-revenue chart, lead status distribution, recent activities. **All figures come from the API.** |
| **Customers** | Full CRUD, search (name, email or company), status and industry filters, sorting, detail page with deals, interaction history and AI summary |
| **Leads** | CRUD, inline salesperson assignment and status updates, search and filters (status, source, salesperson), **conversion to a customer** with an optional opportunity |
| **Sales Pipeline** | Kanban board (New → Qualified → Proposal → Negotiation → Won/Lost), drag-and-drop or dropdown stage changes, deal value, expected close date, salesperson, pipeline summary and weighted forecast |
| **Activities** | Calls, meetings, emails, tasks and reminders, with customer reference, due date, priority and status; overdue detection, one-click complete, filters |
| **AI Assistant** | Customer profile summary, follow-up email generator (tone and purpose), Q&A about a customer or the whole CRM, next-best-action suggestions, interaction-history summary |
| **FAQ Assistant** | Upload `.txt`/`.md` FAQ documents, passage chunking, BM25 retrieval, grounded answers with source references, and a fallback when the answer isn't in the documents |
| **Settings** | Profile, team list, role-permission matrix, live system status (API, database, AI mode) |
| **Security** | JWT authentication, role-based access control (admin / manager / sales rep), validated inputs, server-side-only API key, contact details withheld from the LLM |

### AI modes
Every AI response carries `mode` and `fallback_reason`, and the UI labels each answer:

| Response | Meaning | UI label |
|---|---|---|
| `mode: "live"` | Claude generated the answer | **AI generated · live** |
| `mode: "demo"`, `fallback_reason: null` | No API key configured; deterministic, rule-based answer built from real CRM data | **Demo mode · deterministic response** |
| `mode: "demo"`, `fallback_reason: "Live AI unavailable: …"` | A key is configured but the provider failed (timeout, outage, auth, rate limit); a deterministic answer is served instead | **Demo fallback · *reason*** |

Set `AI_FALLBACK_TO_DEMO=false` to return HTTP errors (502/503/504) instead of fallback answers.

## Live AI setup (Anthropic)

The API key lives **only** in `backend/.env`. That file is git-ignored, excluded from the Docker build context and never sent to the browser.

1. Create a key in the Anthropic Console: https://console.anthropic.com/settings/keys
2. Copy the template and paste the key after `ANTHROPIC_API_KEY=` in an editor. Don't paste it into chat, tickets or commits.
   ```bash
   cp backend/.env.example backend/.env
   ```
3. Restart the backend: `docker compose up -d --build backend`. Compose loads `backend/.env` through `env_file`. For local runs, uvicorn started from `backend/` reads it directly.
4. Verify that the configured model exists for your key and that a real request succeeds:
   - UI: **Settings → System status → Test AI connection** (manager or admin)
   - API: `POST /api/ai/verify` (manager or admin)
   - CLI: `cd backend && python -m scripts.verify_live_ai` (never prints the key)

**Live features:** customer profile summary, customer Q&A and insights, follow-up email, next-action recommendations, interaction-history summary, and FAQ answers.

**FAQ grounding.** FAQ answers stay grounded in the uploaded documents:
- BM25 retrieval picks the passages.
- Claude is called only when relevant passages exist, and is told to answer only from them with `[n]` citations.
- A `NOT_FOUND` reply maps to the "couldn't find an answer" fallback.
- Source citations are always returned from retrieval, not from the model.

**What is sent to Anthropic:**
- Name, company, industry, status and dates
- Deal titles, stages and amounts
- Activity titles and descriptions
- CRM aggregates

**What is never sent:**
- Customer email or phone
- Account-owner names
- User emails or passwords
- The API key

Free text (activity notes, questions, email purpose and context) passes through `app/services/pii.py`, which redacts the following before sending:
- emails
- phone numbers
- card-like numbers
- `password:`/`token:`-style values
- `sk-ant-` keys

**Timeouts and errors.**
- Read timeout: `AI_TIMEOUT_SECONDS`, default 45 s. Connect timeout: `AI_CONNECT_TIMEOUT_SECONDS`, default 5 s.
- One SDK retry for transient errors (`AI_MAX_RETRIES`).
- Provider errors map to safe messages; raw provider errors and keys are never returned to the client.

## Screens

**Navigation:** left sidebar and top bar, collapsing to a drawer on mobile.

| Screen | Layout |
|---|---|
| Dashboard | 8 KPI cards, bar charts, recent-activity feed |
| Customers / Leads / Activities | Filter row above a data table |
| Sales Pipeline | Six stage columns with deal cards |
| AI Assistant | Tabs: Customer assistant, Follow-up email, FAQ assistant |

---

## Quick start (Docker)

Prerequisites: Docker Desktop (or Docker Engine with Compose v2+).

```bash
cp .env.example .env                  # optional: ports and secrets
cp backend/.env.example backend/.env  # optional: add ANTHROPIC_API_KEY for live AI
docker compose up --build
```

| Service | URL |
|---|---|
| Web app | http://localhost:3000 |
| API | http://localhost:8000/api |
| OpenAPI docs | http://localhost:8000/docs |

On first start the backend creates the tables and seeds demo data: 4 users, 12 customers, 14 leads, 19 opportunities, 16 activities and a sample FAQ document. Set `SEED_DEMO_DATA=false` to start empty.

Useful commands:
```bash
docker compose logs -f backend        # backend logs
docker compose down                   # stop
docker compose down -v                # stop and wipe the database (re-seeds on next start)
```

If port 8000 or 3000 is taken, set `BACKEND_PORT` or `FRONTEND_PORT` in `.env`. PostgreSQL is deliberately not published to the host.

> **Windows + Git Bash:** if `docker compose up --build` fails with `additional privileges requested: --allow=fs.read=...`, run the same command from PowerShell or cmd. This is a Compose/Buildx path-handling quirk under Git Bash.

## Local development (without Docker)

**Backend** (Python 3.13):
```bash
cd backend
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# Point at a local PostgreSQL...
export DATABASE_URL="postgresql+psycopg://crm:crm_password@localhost:5432/crm"
# ...or use SQLite for a quick spin:  export DATABASE_URL="sqlite:///./crm.db"
# Live AI (optional): put ANTHROPIC_API_KEY in backend/.env (see Live AI setup)

uvicorn app.main:app --reload --port 8000
```

**Frontend** (Node 22):
```bash
cd frontend
npm install
npm run dev                            # http://localhost:5173 (proxies /api to localhost:8000)
```
Set `VITE_PROXY_TARGET` if the API runs on another port.

## Testing

```bash
cd backend
pytest -q
```

There are 89 tests. They run against an isolated in-memory SQLite database with foreign keys enforced, and cover:

| Area | Tests |
|---|---|
| Auth | Login, invalid credentials, missing or invalid token, role-based delete restriction |
| Customer CRUD | Search, filters, LIKE-wildcard escaping, duplicate email (409), invalid input (422), not-found (404), null required fields |
| Leads | CRUD, assignment, filters, conversion (new customer, existing customer, double conversion, unqualified lead) |
| Opportunities | Stage updates, `closed_at` lifecycle, validation, pipeline summary maths, cascade delete |
| Activities | CRUD, `completed_at` lifecycle, overdue filter, validation |
| Dashboard | Every KPI checked against a known dataset, monthly sales bucketing, parameter validation |
| AI | Demo mode for every endpoint; FAQ upload, retrieval, fallback, upload limits and RBAC |
| Live AI | The real `LLMClient` with the SDK network call stubbed: successful live responses for every feature, request parameters (model, effort, timeouts, retries), mapping of timeout/connection/401/403/404/429/400/500/refusal/empty responses, labeled demo fallback or HTTP error on provider failure, missing or placeholder key → demo, **PII never reaches the prompt** (contact details, owner, passwords and emails/phones typed into notes or questions), `/api/ai/verify` RBAC and model checks |
| Deployment config | `DATABASE_URL` driver rewrite and precedence, Supabase SSL and pool settings, production guards (placeholder JWT secret, SQLite), no `create_all` or seeding in production, fail-fast on missing tables, CORS origins |

The tests never call the real API. Real connectivity is checked with `/api/ai/verify` or `python -m scripts.verify_live_ai`.

CI (`.github/workflows/ci.yml`) runs the backend tests and the frontend type-check and build on every push and pull request.

## Project structure

```
├── backend/
│   ├── app/
│   │   ├── api/routes/      # auth, customers, leads, opportunities, activities, dashboard, ai/faq
│   │   ├── core/            # settings, enums, security (JWT, hashing)
│   │   ├── database/        # engine & session
│   │   ├── models/          # SQLAlchemy models
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── services/        # business logic, AI, retrieval, seeding
│   │   └── main.py
│   ├── tests/
│   ├── Dockerfile
│   └── requirements*.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # ui/ (Button, Modal, Table…), forms/, charts/
│   │   ├── hooks/           # useAuth, useAsync, useToast, useLookups
│   │   ├── layouts/         # AppLayout (sidebar + top bar)
│   │   ├── pages/           # one file per screen
│   │   ├── services/        # Axios client + typed API modules
│   │   ├── types/
│   │   └── utils/
│   ├── Dockerfile
│   └── nginx.conf
├── docs/
│   ├── architecture.md      # diagrams, data model, flows, security
│   └── api.md               # endpoint reference
├── docker-compose.yml
└── .env.example
```

## Configuration

Backend variables. In production, set them in the Render dashboard. Locally, use `backend/.env` or the root `.env` used by Compose.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | unset | SQLAlchemy URL. `postgres://` and `postgresql://` are rewritten to `postgresql+psycopg://` (psycopg 3). Takes precedence over `LOCAL_DATABASE_URL` |
| `LOCAL_DATABASE_URL` | set by Compose | Local Docker PostgreSQL; used only when `DATABASE_URL` is unset |
| `DATABASE_SSLMODE` | unset | libpq `sslmode`. If unset, Supabase hosts get `require`, and an `sslmode` in the URL is respected |
| `DATABASE_POOL_SIZE` / `DATABASE_MAX_OVERFLOW` | `5` / `10` | SQLAlchemy pool per process; keep the total under the Supabase pooler's pool size |
| `ENVIRONMENT` | `development` | `production` enables the production guards described below |
| `AUTO_CREATE_TABLES` | `true`; `false` in production | Create missing tables at startup. When off, the app only checks that all 7 tables exist and refuses to start otherwise |
| `SEED_DEMO_DATA` | `true` | Seed demo data when the users table is empty. **Always ignored in production** |
| `JWT_SECRET` | dev placeholder | 32+ random characters. Production refuses to start with a placeholder |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173` | Comma-separated exact origins (a trailing `/` is tolerated) |
| `CORS_ORIGIN_REGEX` | unset | Optional extra origin regex, e.g. Vercel preview URLs |
| `ANTHROPIC_API_KEY` | empty | Backend only. Enables live AI; empty means demo mode |
| `AI_MODEL` | `claude-opus-5-5` | Claude model ID, checked by `/api/ai/verify` |
| `AI_EFFORT` | `low` | `low`, `medium`, `high`, `xhigh` or `max` |
| `AI_TIMEOUT_SECONDS` / `AI_CONNECT_TIMEOUT_SECONDS` | `45` / `5` | Provider request timeouts |
| `AI_MAX_RETRIES` / `AI_MAX_OUTPUT_TOKENS` | `1` / `4000` | SDK retries; output cap per request |
| `AI_FALLBACK_TO_DEMO` | `true` | Serve labeled demo answers on provider failure (`false` → HTTP error) |
| `PORT` | `8000` | Port the container listens on (Render sets this) |
| `BACKEND_PORT` / `FRONTEND_PORT` | `8000` / `3000` | Compose host ports |

Frontend (build time): `VITE_API_BASE_URL` only, for example `https://nimbus-crm-api.onrender.com/api`. Every `VITE_*` variable is compiled into public JavaScript, so never put a database URL, API key or JWT secret in one.

## Deployment: Render (API) + Supabase (PostgreSQL) + Vercel (frontend)

### What production does differently
- **Schema:** with `ENVIRONMENT=production`, the app does not run `create_all`. It runs a read-only check that the 7 tables exist (`users`, `customers`, `leads`, `opportunities`, `activities`, `faq_documents`, `faq_chunks`) and fails the deploy if any is missing. It never alters, drops or reseeds existing data. There are no migrations; schema changes must be applied to Supabase by hand.
- **Seeding:** demo data is never seeded in production, even if `SEED_DEMO_DATA=true`.
- **Secrets:** startup fails on a placeholder `JWT_SECRET` or a SQLite URL.

### 1. Supabase
1. Use the **Session Pooler** connection string (Connect → Session pooler, port 5432). It works over IPv4, which Render needs; the direct `db.<ref>.supabase.co` host is IPv6-only. The pooler username looks like `postgres.<project-ref>`.
2. Don't use the Transaction Pooler (port 6543). psycopg 3 prepares repeated statements, which transaction pooling doesn't support.
3. Enable Row Level Security on the 7 tables, or disable the Data API for `public`. Otherwise Supabase's public API with the anon key can read them. The backend connects as `postgres` and is not affected by RLS.

### 2. Render web service (backend)
1. **New → Web Service**, connect the repository.
2. Settings:
   - Root directory: `backend`
   - Runtime: Docker (uses `backend/Dockerfile`)
   - Health check path: `/api/health`
   - Instances: 1
3. Environment variables (Render dashboard → Environment; mark secrets as secret):

   | Variable | Value |
   |---|---|
   | `ENVIRONMENT` | `production` |
   | `DATABASE_URL` | `postgresql+psycopg://postgres.<ref>:<url-encoded-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require` |
   | `JWT_SECRET` | output of `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
   | `CORS_ORIGINS` | `https://<your-app>.vercel.app` (plus any custom domain) |
   | `SEED_DEMO_DATA` | `false` |
   | `AUTO_CREATE_TABLES` | `false` |
   | `DATABASE_POOL_SIZE` / `DATABASE_MAX_OVERFLOW` | `5` / `5` (keep under the Supabase pool size) |
   | `ANTHROPIC_API_KEY` | your key (optional; without it AI runs in demo mode) |
   | `CORS_ORIGIN_REGEX` | optional, e.g. `^https://<your-app>-[a-z0-9-]+\.vercel\.app$` for preview deploys |

   Do not set `PORT`; Render provides it and the container listens on it.
4. After deploy, check `https://<service>.onrender.com/api/health`. It should return `{"status":"ok","database":"ok",...}`. The log line `Database: aws-0-…pooler.supabase.com:5432/postgres (environment=production)` confirms the target; the password is never logged.

### 3. Vercel (frontend)
1. Import the repo and set the root directory to `frontend` (framework preset: Vite).
2. Environment variable: `VITE_API_BASE_URL=https://<service>.onrender.com/api`. It is baked in at build time, so redeploy after changing it.
3. `frontend/vercel.json` rewrites client-side routes (e.g. `/customers/12`) to `index.html`.
4. Add the Vercel URL to `CORS_ORIGINS` on Render.

### Local development stays unchanged
`docker compose up` keeps using the local PostgreSQL container through `LOCAL_DATABASE_URL`, unless `backend/.env` sets `DATABASE_URL`. **Don't put the production Supabase URL in `backend/.env`**: local runs would then read and write production data.

## Known limitations / roadmap

- **Embedding-based retrieval (pending).** FAQ search uses BM25 keyword ranking, which works offline. Vector search with pgvector would need a configured embedding provider.
- **Only text FAQ files.** `.txt` and `.md` are supported; PDF and DOCX extraction is not implemented.
- **No schema migrations.** Tables are created at startup; Alembic is the next step.
- **No pagination in the UI.** The API supports `skip`/`limit` and `X-Total-Count`, but the UI loads up to 500 rows per list.
- **No user administration UI.** Users are seeded. There are no refresh tokens and no login rate limiting.
- **Limited frontend tests.** Critical UI workflows were verified with a scripted browser run against the Docker stack, but no automated frontend test suite is committed.

See [docs/architecture.md](docs/architecture.md) for design details and [docs/api.md](docs/api.md) for the full API reference.
