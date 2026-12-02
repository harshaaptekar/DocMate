# ADR 0001 — Serverless hosting with local Docker parity

**Status:** Accepted (Dec 2026)

## Context
DocMate is a portfolio project. It must be live on AWS but cost close to nothing when idle. The original spec used ECS + ALB + RDS (always-on, ~$60+/month). The shared `infra.md` spec overrides hosting decisions.

## Decision
- API and workers run as **Lambda container images** (FastAPI wrapped by Lambda Web Adapter).
- Quiz rooms use **API Gateway WebSocket API**; game state and leaderboards live in **Valkey Serverless**.
- Data: **Aurora Serverless Postgres** (pgvector, scales to 0), **S3**, **SQS**.
- One environment (prod) plus branch previews.
- Every cloud service sits behind an interface (`Queue`, `ObjectStorage`, `Cache`, `RealtimeGateway`…) with a local implementation, so `docker compose up` runs the same app without AWS.

## Consequences
- **Good:** ~$15–25/month total; no servers to patch; scales on demand.
- **Bad:** cold starts (1–3 s), Aurora resume (~15 s), WebSocket broadcast is one API call per connection. The 10k-player test must use batched leaderboard pushes.
- **Upgrade path:** the same image can move to ECS behind an ALB without code changes.
