# API Reference

Base URL: `/api`. Interactive OpenAPI docs are served by the backend at **`/docs`** (Swagger UI) and **`/redoc`**.

All endpoints except `POST /api/auth/login` and `GET /api/health` require `Authorization: Bearer <token>`.

**Conventions**
- Request and response bodies are JSON (FAQ upload is `multipart/form-data`).
- Money is returned as a decimal string, e.g. `"25000.00"`.
- Datetimes are ISO 8601 in UTC; `expected_close_date` is a plain `YYYY-MM-DD` date.
- Error responses look like `{"detail": "..."}`. Validation errors (422) return FastAPI's standard list of field errors.

| Status | Meaning |
|---|---|
| 200 / 201 / 204 | Success / created / deleted |
| 401 | Missing or invalid token, or wrong credentials |
| 403 | Authenticated but the role is not allowed |
| 404 | Resource not found |
| 409 | Conflict (duplicate email, lead already converted, unqualified lead) |
| 413 / 415 | Upload too large / unsupported file type |
| 422 | Validation error (bad field values, unknown foreign key, missing required input) |
| 502 / 503 | AI provider error / AI provider unavailable or misconfigured |

## Auth & users

| Method | Path | Description |
|---|---|---|
| POST | `/auth/login` | Body `{email, password}` returns `{access_token, token_type, user}` |
| GET | `/auth/me` | Current user |
| GET | `/users` | Active users (for assignment dropdowns) |
| GET | `/health` | Liveness, database connectivity and AI mode |

## Dashboard

| Method | Path | Description |
|---|---|---|
| GET | `/dashboard/summary` | Counts, pipeline value, won/lost, `conversion_rate` (converted leads / all leads, %), `win_rate` (won / (won + lost), %), overdue activities, lead status distribution, 8 most recent activities |
| GET | `/dashboard/sales?months=6` | Won revenue, won count and lost count per month for the last 1–24 months (grouped by `closed_at`) |

## Customers

| Method | Path | Description |
|---|---|---|
| GET | `/customers` | Query: `search` (name/email/company), `status`, `industry`, `owner_id`, `sort` (`created_desc`\|`created_asc`\|`name_asc`\|`name_desc`), `skip`, `limit` (≤500). Header `X-Total-Count`. |
| GET | `/customers/industries` | Distinct industries (for filters) |
| POST | `/customers` | Create. Required: `name`, `email`. 409 on duplicate email. |
| GET | `/customers/{id}` | Detail, including `opportunity_count`, `open_pipeline_value`, `won_value`, `open_activity_count` |
| PUT | `/customers/{id}` | Partial update (only the fields sent are changed) |
| DELETE | `/customers/{id}` | **admin/manager.** Cascades to the customer's opportunities and activities. |

Example:
```json
POST /api/customers
{ "name": "Jane Doe", "email": "jane@acme.com", "phone": "+1 555 0100",
  "company": "Acme", "industry": "Retail", "location": "Austin, TX", "status": "active", "owner_id": 3 }
```

## Leads

| Method | Path | Description |
|---|---|---|
| GET | `/leads` | Query: `search`, `status`, `source`, `assigned_to_id`, `skip`, `limit` |
| POST | `/leads` | Create. `status` cannot be `converted` (it is coerced to `new`). |
| GET | `/leads/{id}` | Single lead |
| PUT | `/leads/{id}` | Partial update; use it for assignment (`assigned_to_id`) and status changes. Setting `converted` here returns 422. |
| DELETE | `/leads/{id}` | **admin/manager** |
| POST | `/leads/{id}/convert` | Body (optional): `{create_opportunity: true, opportunity_title?, opportunity_value?, industry?, location?}`. Returns `{lead, customer, opportunity, customer_created}`. Returns 409 if the lead is already converted or unqualified. |

## Opportunities

| Method | Path | Description |
|---|---|---|
| GET | `/opportunities` | Query: `search` (title/customer), `stage`, `customer_id`, `owner_id` |
| GET | `/opportunities/summary` | Count, total and weighted value per stage; open total; weighted forecast; won/lost totals |
| POST | `/opportunities` | Required: `title`, `customer_id`. Optional: `stage`, `value`, `owner_id`, `expected_close_date`, `notes`. |
| GET | `/opportunities/{id}` | Single opportunity |
| PUT | `/opportunities/{id}` | Partial update; moving to `won`/`lost` sets `closed_at`, reopening clears it |
| DELETE | `/opportunities/{id}` | **admin/manager** |

The weighted forecast uses these stage probabilities: new 10%, qualified 25%, proposal 50%, negotiation 75%.

## Activities

| Method | Path | Description |
|---|---|---|
| GET | `/activities` | Query: `search`, `status`, `type`, `priority`, `customer_id`, `owner_id`, `overdue=true`, `due_before`. Sorted by due date. Each item includes `is_overdue`. |
| POST | `/activities` | Required: `title`. `owner_id` defaults to the current user. |
| GET | `/activities/{id}` | Single activity |
| PUT | `/activities/{id}` | Partial update; `status: "completed"` sets `completed_at` |
| DELETE | `/activities/{id}` | Delete |

## AI

Every AI response includes `mode`: `"live"` (a real LLM answered) or `"demo"` (deterministic, no API key configured).

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/ai/status` | – | `{mode, model, retrieval}` |
| POST | `/ai/customer-summary` | `{customer_id}` | `{customer_id, summary, mode}` |
| POST | `/ai/follow-up-email` | `{customer_id, purpose?, tone?: formal\|friendly\|concise, additional_context?}` | `{customer_id, subject, body, mode}` |
| POST | `/ai/assistant` | `{question, customer_id?, task?: question\|next_actions\|interaction_summary}` | `{answer, task, customer_id, mode}` |
| POST | `/ai/faq-query` | `{question}` | `{answer, found, sources: [{document_id, document_title, chunk_index, excerpt, score}], mode}` |

Rules:
- `assistant` with `task: "question"` requires a non-empty `question`.
- The other `assistant` tasks require `customer_id`.
- If no FAQ passage is relevant, `faq-query` returns `found: false` with a fallback message.

## FAQ knowledge base

| Method | Path | Description |
|---|---|---|
| GET | `/faq/documents` | List documents with passage counts |
| POST | `/faq/documents` | **admin/manager.** Multipart: `file` (`.txt`/`.md`, UTF-8, ≤1 MB), optional `title` |
| POST | `/faq/documents/text` | **admin/manager.** JSON `{title, content}` |
| DELETE | `/faq/documents/{id}` | **admin/manager** |
