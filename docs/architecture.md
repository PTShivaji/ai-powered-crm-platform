# Architecture

Nimbus CRM is a three-tier web application: a React single-page app, a FastAPI REST API, and PostgreSQL. AI features run **only on the backend**, which is the sole holder of the LLM API key.

## System overview

```mermaid
flowchart LR
    subgraph Browser
        SPA["React SPA<br/>(Vite · TypeScript · Tailwind · Recharts)"]
    end

    subgraph Frontend container
        NGINX["nginx<br/>static files + /api reverse proxy"]
    end

    subgraph Backend container
        API["FastAPI app<br/>routers · Pydantic validation · JWT/RBAC"]
        SVC["Service layer<br/>dashboard · lead conversion · AI · FAQ retrieval"]
        ORM["SQLAlchemy 2 ORM"]
    end

    DB[("PostgreSQL 16")]
    LLM["Anthropic Claude API<br/>(optional)"]

    SPA -- "HTTPS /api/* (Bearer JWT)" --> NGINX
    NGINX -- "proxy_pass" --> API
    API --> SVC --> ORM --> DB
    SVC -- "minimised customer context<br/>(no email / phone)" --> LLM
```

`ANTHROPIC_API_KEY` is read only from `backend/.env`. When it is not set, the AI service never calls out: it returns deterministic responses built from real CRM data, labeled `mode: "demo"` in every response and in the UI. If a key is set but the provider fails, the response is a demo answer with `fallback_reason` set. The UI shows it as "Demo fallback", never as a live answer.

## Backend layering

```
app/
  main.py            FastAPI app, CORS, lifespan (create tables + seed), global exception handlers
  api/
    deps.py          DB session, current user (JWT), role checks (require_roles)
    routes/          One router per module: auth, customers, leads, opportunities, activities, dashboard, ai
  schemas/           Pydantic request/response models (validation lives here)
  models/            SQLAlchemy models (constraints + indexes live here)
  services/          Business logic, no HTTP concerns:
                       dashboard_service  aggregations for dashboard and pipeline
                       lead_service       lead -> customer (+ opportunity) conversion
                       customer_context   builds the PII-minimised context sent to the LLM
                       ai_client          Anthropic SDK wrapper, error mapping
                       ai_service         use cases: summary, email, assistant, FAQ (live vs demo)
                       demo_ai            deterministic demo responses
                       faq_service        chunking + BM25 retrieval
                       seed               idempotent demo data
  core/              settings (env vars), enums/value sets, password hashing + JWT
  database/          engine, session factory, declarative Base
```

Routers stay thin: they validate input (Pydantic), check auth and roles (dependencies), and delegate to services.

## Data model

```mermaid
erDiagram
    users ||--o{ customers : "owns"
    users ||--o{ leads : "assigned"
    users ||--o{ opportunities : "owns"
    users ||--o{ activities : "owns"
    users ||--o{ faq_documents : "uploaded"
    customers ||--o{ opportunities : "has"
    customers ||--o{ activities : "has"
    customers ||--o{ leads : "converted from"
    faq_documents ||--o{ faq_chunks : "split into"

    users { int id PK
            string email UK
            string full_name
            string hashed_password
            string role "admin | manager | sales_rep"
            bool is_active }
    customers { int id PK
                string name
                string email UK
                string phone
                string company
                string industry
                string location
                string status "active | prospect | inactive | churned"
                int owner_id FK }
    leads { int id PK
            string name
            string company
            string email
            string phone
            string source
            string status "new | contacted | qualified | unqualified | converted"
            numeric estimated_value
            int assigned_to_id FK
            int converted_customer_id FK
            timestamptz converted_at }
    opportunities { int id PK
                    string title
                    int customer_id FK
                    int owner_id FK
                    string stage "new | qualified | proposal | negotiation | won | lost"
                    numeric value
                    date expected_close_date
                    timestamptz closed_at
                    text notes }
    activities { int id PK
                 string title
                 text description
                 string type "call | meeting | email | task | reminder"
                 int customer_id FK
                 int owner_id FK
                 timestamptz due_date
                 string priority "low | medium | high"
                 string status "pending | in_progress | completed | cancelled"
                 timestamptz completed_at }
    faq_documents { int id PK
                    string title
                    string filename
                    text content
                    int uploaded_by_id FK }
    faq_chunks { int id PK
                 int document_id FK
                 int chunk_index
                 text content }
```

Every table except `faq_chunks` has `created_at` and `updated_at` timestamps (UTC, timezone-aware).

**Integrity rules**
- `CHECK` constraints restrict every enum-like column to its allowed values, and money columns to non-negative.
- Deleting a customer cascades to its opportunities and activities. Deleting a user sets references to `NULL`. Deleting a customer sets `leads.converted_customer_id` to `NULL`.
- Indexes cover foreign keys, status and stage columns, emails, `due_date`, `closed_at` and `created_at`, which are the columns that filters, joins and dashboard queries use.

**Derived fields**
- `opportunities.closed_at` is set when a deal moves to *won* or *lost* and cleared when it is reopened. It drives monthly sales reporting.
- `activities.completed_at` is set when an activity is marked *completed*.

## Key flows

### Lead conversion (`POST /api/leads/{id}/convert`)
1. Reject the request with 409 if the lead is already converted or is *unqualified*.
2. Look up an existing customer with the same email (case-insensitive) and reuse it. Otherwise create a new customer owned by the lead's salesperson.
3. Optionally create an opportunity at the *qualified* stage, defaulting to the lead's estimated value.
4. Mark the lead *converted* and link it to the customer. All of this happens in one transaction.

### AI request
1. The router loads the customer (404 if missing) and validates the request.
2. `customer_context` builds a compact text context: name, company, industry, location, status, today's date, opportunities and up to 15 recent activities (descriptions truncated).
   - Email addresses, phone numbers and account-owner names are never included.
   - Free text (activity notes, the rep's question, email purpose and context) goes through `pii.redact` first.
3. If an API key is configured, `ai_client` calls Claude (`claude-opus-5-5` by default, low effort, server-side refusal fallback enabled).
   - Timeouts: 45 s read, 5 s connect, 1 retry.
   - Provider errors map to safe messages: timeout 504, outage/auth/rate limit 503, bad request 502.
4. `ai_service._run` decides what is returned:
   - live success → `mode: "live"`
   - no key → demo answer, `fallback_reason: null`
   - provider error → demo answer with `fallback_reason` (or the HTTP error if `AI_FALLBACK_TO_DEMO=false`)
5. `POST /api/ai/verify` checks the configured model via the Models API, then sends one real request.

### FAQ assistant (lightweight RAG)
1. An uploaded `.txt` or `.md` file (UTF-8, at most 1 MB, managers and admins only) is split into passages at question and paragraph boundaries.
2. A query is ranked against all passages with **BM25** (pure Python, no embedding provider needed). Passages scoring below a relevance threshold are discarded.
3. If nothing relevant is found, the API returns a fallback message (`found: false`) and the LLM is not called.
4. In live mode, Claude answers **only** from the retrieved passages and cites them as `[1]`, `[2]`. If the passages don't contain the answer, it replies `NOT_FOUND`, which maps to the same fallback message.
5. In demo mode, the top passage is returned verbatim. Sources (document, passage and score) are always returned.

## Security

| Concern | Implementation |
|---|---|
| Secrets | Environment variables only (`.env`, never committed); the LLM key is server-side only |
| Authentication | JWT bearer tokens (HS256, 8h expiry); passwords hashed with PBKDF2-SHA256 (240k iterations, per-user salt) |
| Authorization | Role-based: deletes and FAQ management require `admin` or `manager` |
| Input validation | Pydantic schemas (types, lengths, enums, email format, non-negative money); DB `CHECK` constraints as a second line |
| SQL injection | SQLAlchemy parameterized queries only; `LIKE` wildcards in search terms are escaped |
| CORS | Explicit origin allow-list from `CORS_ORIGINS`; no credentials mode |
| Error leakage | Global handlers return generic 409/500 messages; stack traces are only logged |
| Logging | No customer data or prompts are logged; AI errors log the status code only |
| AI data minimisation | Contact details are excluded from LLM context (covered by a test) |
| Transport/headers | nginx adds `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; the database is not exposed outside the Docker network |
| Container | Backend runs as an unprivileged user |

## Trade-offs and next steps

- **Schema migrations:** tables are created with `create_all` at startup, which is fine for an MVP. The next step is Alembic for versioned migrations.
- **Retrieval:** BM25 keyword retrieval works with no external dependency. Embedding-based retrieval with pgvector is the planned upgrade, once an embedding provider is chosen.
- **Pagination:** list endpoints support `skip`/`limit` and return `X-Total-Count`, but the UI loads up to 500 rows and doesn't paginate yet.
- **Auth hardening:** add refresh tokens, login rate limiting, and user management screens.
