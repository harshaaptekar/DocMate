# DocMate — Low-level design

## 1. Layers

```mermaid
flowchart TB
    MW[Middleware chain] --> R[Routers<br/>REST / GraphQL / SSE]
    R --> SV[Services<br/>use cases]
    SV --> PO[Policies<br/>who may do what]
    SV --> RP[Repositories<br/>+ Unit of Work]
    SV --> IN[Integrations<br/>AI client, storage, queue, cache]
    RP --> DB[(Postgres)]
    IN --> EXT[(S3, SQS, Valkey, Control Center)]
```

Rules:
- Routers only translate HTTP ↔ service calls. No business logic.
- Services hold business logic. They never import FastAPI or SQL.
- Every external system sits behind an abstract class in `app/integrations/`, with one cloud and one local implementation.

## 2. Middleware chain (request order)

```mermaid
flowchart LR
    REQ[Request] --> RID[RequestId] --> LOG[AccessLog] --> SEC[SecurityHeaders + CORS] --> RL[RateLimit] --> AUTH[Auth] --> WS[Workspace] --> IDEM[Idempotency] --> H[Handler]
    H -. domain error .-> EH[ErrorHandler<br/>one JSON error format]
```

Built in the skeleton: RequestId, AccessLog, SecurityHeaders, CORS, RateLimit, ErrorHandler.
Added in M1 with auth: Auth, Workspace (sets the Postgres RLS context), Idempotency.

## 3. Module layout

| Package | Holds |
|---|---|
| `app/main.py` | `create_app()` factory: wires middleware and routers |
| `app/resources.py` | Builds DB, Valkey, AI client, rate limiter, health checks from settings |
| `app/shared/` | Settings, error types, request context, logging |
| `app/middleware/` | One class per middleware |
| `app/api/rest/` | REST routers (health, uploads, webhooks, public API) |
| `app/integrations/` | `AIClient` now; `ObjectStorage`, `Queue`, `RealtimeGateway` in M1+ |
| `app/ratelimit/` | `RateLimiter` (token bucket): Valkey Lua script or in-memory |
| `app/health/` | `HealthCheck` (ABC) → `DatabaseCheck`, `CacheCheck` |
| `app/db/` | SQLAlchemy models, engine/session factory |
| `migrations/` | Alembic migrations |

## 4. Design patterns used so far

| Pattern | Where | Why |
|---|---|---|
| Factory | `create_app()`, `Resources.from_settings()` | One place decides which implementation to use |
| Adapter | `OpenAICompatibleClient` | Infrastructure behind a stable interface |
| Strategy | `RateLimiter` → `RedisRateLimiter` / `InMemoryRateLimiter`, `HealthCheck` list | Swap behaviour without changing callers |
| Chain of Responsibility | Middleware | Small single-purpose steps |
| Template Method | `HealthCheck.run()` (timing + error handling) → `_probe()` | Shared flow, specific step per check |

## 5. Error format

Every error, from any layer, returns:

```json
{"error": {"code": "rate_limited", "message": "Too many requests", "request_id": "…"}}
```

Domain code raises `AppError` subclasses (`NotFoundError`, `ForbiddenError`, `RateLimitedError`, …).
The error handler maps them to HTTP status codes. Unknown exceptions become `500 internal_error` and are logged with the request id.
