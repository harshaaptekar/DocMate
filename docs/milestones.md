# DocMate — Build plan

Full feature list: `docmate.md`. Hosting: `infra.md`.

| Milestone | Scope | Status |
|---|---|---|
| **M0 – Skeleton** | Repo, config, middleware, error format, health checks, M1 schema + migration, local stack, CI | ✅ Done |
| **M1 – Files & Ask** | Google/GitHub OAuth, workspaces + RLS, S3 presigned upload, PDF/CSV/XLSX ingestion, chunk + embed, RAG + SQL answers with citations over SSE, minimal React UI | Next |
| **M2 – Fast & smart** | Router (Jev fast path), hybrid answers, answer cache, charts, insights, GraphQL | |
| **M3 – Quiz Rooms** | Quiz generation, realtime service, game engine, leaderboard | |
| **M4 – Scale proof** | k6 10k-player test, backpressure, reconnects | |
| **M5 – Analyst Agent** | Step Functions runs, Control Center sandbox | |
| **M6 – Collaboration** | Dashboards, alerts, sharing, webhooks, connectors, flashcards | |
| **M7 – Production** | Terraform app stack, deploy pipeline, monitoring | |

## M1 task order

1. **Auth**: OAuth login (Authlib), server-side sessions in Valkey, `AuthMiddleware`, `users` / `auth_identities` repos.
2. **Workspaces**: create/list, memberships, `WorkspaceMiddleware` sets `app.workspace_id`, RLS policies + isolation test.
3. **Storage + upload**: `ObjectStorage` (S3 / LocalStack), presigned multipart, confirm endpoint, outbox event.
4. **Queue + worker**: `Queue` (SQS / LocalStack), outbox publisher, worker entrypoint, progress events.
5. **Ingestion**: `ParserFactory` → PDF, CSV/XLSX parsers; tables → Parquet; profiler; chunker; embedder.
6. **Ask**: `QueryPipeline` (validate → plan → safety → execute → answer), RAG retriever, DuckDB executor, SSE stream.
7. **Web UI**: login, upload with live status, chat with citations.
