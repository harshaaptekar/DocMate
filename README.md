# DocMate

**Turn any file into answers, insights and live quizzes.**

Upload a PDF, spreadsheet or link. Ask questions and get answers with sources. Get automatic insights and charts. Turn the same file into a live quiz that 10,000 people can play on their phones.

> **Status: M0 (skeleton) done.** The API runs with config, middleware, a standard error format, health checks, the M1 database schema with row-level security, and CI. Feature work starts with M1 — see [docs/milestones.md](docs/milestones.md).

---

## Quick start

Needs **Docker** and, for running outside Docker, **[uv](https://docs.astral.sh/uv/)**.

```bash
git clone https://github.com/<you>/docmate && cd docmate
cp .env.example .env     # add AI_API_KEY (OpenAI, Control Center or leave empty for now)
make up                  # Postgres + pgvector, Valkey, migrations, API
```

Open **http://localhost:8000/docs** for the API, or check:

```bash
curl localhost:8000/healthz   # {"status":"ok"}         process is up
curl localhost:8000/readyz    # database + cache checks  dependencies are up
```

### Develop on your machine

```bash
make install     # uv sync
make up          # databases (the API container can stay running or be stopped)
make run         # API with auto-reload on :8000
make check       # lint + type check + tests (same as CI)
```

Run `make help` to see every command.

---

## How it is built

| Part | Choice | Why |
|---|---|---|
| API | FastAPI (Python 3.12) | Async, typed, OpenAPI docs for free |
| App data + search | Postgres 17 + pgvector + tsvector | One database for data, keyword and vector search |
| Analytics on spreadsheets | DuckDB over Parquet (M1) | Columnar scans, no extra server — [ADR 0002](docs/adr/0002-two-storage-engines.md) |
| Cache, rate limits, live game state | Valkey | Atomic Lua scripts, sorted sets for leaderboards |
| AI | Any OpenAI-compatible API | Control Center in prod, OpenAI or Ollama locally — [ADR 0004](docs/adr/0004-openai-compatible-ai-client.md) |
| Hosting | AWS serverless: Lambda, API Gateway, Aurora Serverless | Near-zero cost when idle — [ADR 0001](docs/adr/0001-serverless-hosting.md) |

Same container image runs locally (uvicorn) and on Lambda (Lambda Web Adapter). Cloud services sit behind interfaces with local implementations, so `make up` needs no AWS account.

**Design docs**

- [Architecture (HLD)](docs/architecture.md) — system diagram, upload and ask flows
- [Low-level design](docs/lld.md) — layers, middleware order, patterns, error format
- [Data model](docs/data-model.md) — tables, indexes, row-level security
- [Decisions (ADRs)](docs/adr/) — why each big choice was made
- [Milestones](docs/milestones.md) — build plan

### What happens to a request

```mermaid
flowchart LR
    A[Request] --> B[Request ID] --> C[Access log] --> D[Security headers<br/>+ CORS] --> E[Error guard] --> F[Rate limit] --> G[Route]
```

Every error, anywhere, comes back in one shape:

```json
{"error": {"code": "rate_limited", "message": "Too many requests", "request_id": "6f1c…"}}
```

### Project layout

```
app/
  main.py          create_app(): wires middleware + routers
  resources.py     builds DB, cache, AI client, rate limiter from settings
  shared/          settings, errors, request context, JSON logging
  middleware/      one class per concern (plain ASGI, streaming-safe)
  ratelimit/       token bucket: Valkey (Lua) and in-memory strategies
  health/          readiness checks (database, cache)
  integrations/    AI client (OpenAI-compatible)
  db/              SQLAlchemy models, async engine
  api/rest/        REST routes
migrations/        Alembic (schema + RLS policies)
tests/             pytest
docs/              HLD, LLD, data model, ADRs, milestones
```

---

## Security notes

- **Row-level security** isolates workspaces inside Postgres. The app sets `app.workspace_id` per transaction; without it, tenant tables return no rows.
- The API connects as `docmate_app`, a **non-owner, non-superuser** role, so RLS always applies. Migrations run as the owner (`docmate`).
- Client-supplied `X-Request-ID` values are accepted only if they match a safe pattern.
- Validation errors never echo input values back; 500s never leak exception details.

## Configuration

All settings come from environment variables (see [.env.example](.env.example) and `app/shared/config.py`).

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | local Postgres | `postgresql+asyncpg://…` |
| `CACHE_URL` | `redis://localhost:6379/0` | `memory://` = in-process (tests only) |
| `RATE_LIMIT_CAPACITY` / `RATE_LIMIT_REFILL_PER_SECOND` | `60` / `1.0` | Token bucket per client |
| `AI_BASE_URL` / `AI_API_KEY` | OpenAI | Point at Control Center or Ollama instead |
| `AI_CHAT_MODEL` / `AI_EMBEDDING_MODEL` | `gpt-4.1-mini` / `text-embedding-3-small` | Embedding size is fixed at 1536 by the schema |

## License

MIT
