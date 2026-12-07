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
- **Live:** set `ANTHROPIC_API_KEY` and the backend calls Claude (`claude-opus-5-5`, low effort, server-side refusal fallback enabled).
- **Demo:** with no key, every AI endpoint returns a **deterministic, rule-based response built from real CRM data**. Responses carry `mode: "demo"` and the UI shows a "Demo mode" label. Errors from a configured provider are shown as errors, never as fake answers.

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
cp .env.example .env          # optional: edit secrets, add ANTHROPIC_API_KEY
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
export ANTHROPIC_API_KEY=...           # optional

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

There are 39 tests. They run against an isolated in-memory SQLite database with foreign keys enforced, and cover:

| Area | Tests |
|---|---|
| Auth | Login, invalid credentials, missing or invalid token, role-based delete restriction |
| Customer CRUD | Search, filters, LIKE-wildcard escaping, duplicate email (409), invalid input (422), not-found (404), null required fields |
| Leads | CRUD, assignment, filters, conversion (new customer, existing customer, double conversion, unqualified lead) |
| Opportunities | Stage updates, `closed_at` lifecycle, validation, pipeline summary maths, cascade delete |
| Activities | CRUD, `completed_at` lifecycle, overdue filter, validation |
| Dashboard | Every KPI checked against a known dataset, monthly sales bucketing, parameter validation |
| AI | Demo mode for every endpoint; live mode with a fake client (response parsing, **contact details excluded from the prompt**); provider failure returns 502, not a fake answer; FAQ upload, retrieval, fallback, upload limits and RBAC |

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

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | set by Compose | SQLAlchemy URL (`postgresql+psycopg://…`) |
| `JWT_SECRET` | dev placeholder | **Change in production** (32+ random characters) |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173` | Comma-separated allow-list |
| `ANTHROPIC_API_KEY` | empty | Enables live AI; empty means demo mode |
| `AI_MODEL` | `claude-opus-5-5` | Claude model ID |
| `AI_EFFORT` | `low` | `low`, `medium` or `high`; higher is more thorough but slower |
| `SEED_DEMO_DATA` | `true` | Seed demo data when the users table is empty |
| `BACKEND_PORT` / `FRONTEND_PORT` | `8000` / `3000` | Host ports |

## Deployment notes

The Compose stack is production-shaped:
- multi-stage frontend build served by nginx
- non-root backend container
- health checks gate startup order
- the database stays on the private network

For a real deployment:
1. Set a strong `JWT_SECRET` and database password, and restrict `CORS_ORIGINS` to your domain.
2. Terminate TLS in front of the frontend container (load balancer, Caddy or Traefik).
3. Use a managed PostgreSQL (e.g. AWS RDS or Azure Database for PostgreSQL) via `DATABASE_URL`.
4. Keep the API key in a secrets manager and inject it as `ANTHROPIC_API_KEY`.
5. Set `SEED_DEMO_DATA=false`.

## Known limitations / roadmap

- **Embedding-based retrieval (pending).** FAQ search uses BM25 keyword ranking, which works offline. Vector search with pgvector would need a configured embedding provider.
- **Only text FAQ files.** `.txt` and `.md` are supported; PDF and DOCX extraction is not implemented.
- **No schema migrations.** Tables are created at startup; Alembic is the next step.
- **No pagination in the UI.** The API supports `skip`/`limit` and `X-Total-Count`, but the UI loads up to 500 rows per list.
- **No user administration UI.** Users are seeded. There are no refresh tokens and no login rate limiting.
- **Limited frontend tests.** Critical UI workflows were verified with a scripted browser run against the Docker stack, but no automated frontend test suite is committed.

See [docs/architecture.md](docs/architecture.md) for design details and [docs/api.md](docs/api.md) for the full API reference.
