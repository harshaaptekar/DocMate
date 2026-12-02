# DocMate — High-level design

DocMate turns files into answers, insights and live quizzes. This page shows how the pieces fit together.
Hosting follows the shared `infra.md` spec: **serverless on AWS**, with the same code running locally in Docker.

## 1. System overview

```mermaid
flowchart LR
    subgraph Clients
        WEB[Web app<br/>React + TS]
        PHONE[Player phones<br/>mobile web]
        WIDGET[Embed widget]
    end

    subgraph Edge
        CF[CloudFront + S3<br/>static frontends]
        APIGW[API Gateway<br/>REST + streaming]
        WSGW[API Gateway<br/>WebSocket]
    end

    subgraph Compute
        API[api Lambda<br/>FastAPI: GraphQL, REST, SSE]
        RT[realtime Lambda<br/>quiz rooms, presence]
        WORKER[worker Lambdas<br/>ingest, index, insights, quizzes]
        SFN[Step Functions<br/>Analyst Agent runs]
    end

    subgraph Data
        PG[(Aurora Postgres<br/>+ pgvector)]
        VK[(Valkey<br/>cache, rate limits,<br/>leaderboards)]
        S3[(S3<br/>files, Parquet)]
        SQS[[SQS + DLQ]]
    end

    CC[Control Center<br/>AI gateway + sandboxes]

    WEB --> CF
    WEB --> APIGW
    WIDGET --> APIGW
    PHONE --> WSGW
    APIGW --> API
    WSGW --> RT
    API --> PG
    API --> VK
    API --> S3
    API -- outbox --> SQS
    SQS --> WORKER
    WORKER --> PG
    WORKER --> S3
    RT --> VK
    SFN --> CC
    API --> CC
    WORKER --> CC
```

## 2. Services

| Service | Job | Local | AWS |
|---|---|---|---|
| `api` | GraphQL, REST, SSE answers, auth | FastAPI in Docker | Lambda (Web Adapter) behind API Gateway |
| `realtime` | Quiz rooms, presence, live progress | FastAPI WebSockets | API Gateway WebSocket → Lambda |
| `worker` | Ingest, index, insights, quizzes, webhooks | In-process / LocalStack SQS consumer | SQS → Lambda |
| `web` | React SPA + player view | Vite dev server | S3 + CloudFront |

All services share **one container image**; each Lambda runs it with a different command.

## 3. Upload → ready (M1)

```mermaid
sequenceDiagram
    participant C as Client
    participant A as api
    participant S as S3
    participant DB as Postgres
    participant Q as SQS
    participant W as worker
    participant CC as Control Center

    C->>A: createUploadUrl(name, size)
    A-->>C: presigned multipart URL
    C->>S: upload parts directly
    C->>A: confirmUpload(fileId)
    A->>DB: insert file_version + outbox_event (one transaction)
    DB-->>Q: outbox publisher sends event
    Q->>W: file.uploaded
    W->>S: read file
    W->>W: parse → tables to Parquet → chunk
    W->>CC: embed chunks
    W->>DB: write chunks (embedding + tsv), status = ready
    W-->>C: progress events (Valkey pub/sub → WebSocket)
```

## 4. Ask pipeline (M1 → M2)

```mermaid
flowchart LR
    Q[Question] --> V[Validate] --> CA[Cache] --> I[Intent] --> P[Plan] --> SF[Safety] --> E[Execute] --> AN[Answer] --> F[Format]
    CA -- hit --> OUT[Answer + citations]
    F --> OUT
    E --> RAG[Hybrid retrieval<br/>tsvector + pgvector]
    E --> SQL[DuckDB over Parquet]
```

M1 builds Validate, Plan (RAG or SQL by a simple LLM router), Safety, Execute, Answer.
M2 adds Cache, the Jev fast path and Hybrid answers.

## 5. Key decisions

| Decision | Record |
|---|---|
| Serverless hosting with local Docker parity | [ADR 0001](adr/0001-serverless-hosting.md) |
| Postgres for app data, DuckDB over Parquet for analytics | [ADR 0002](adr/0002-two-storage-engines.md) |
| Outbox pattern for events and webhooks | [ADR 0003](adr/0003-outbox-pattern.md) |
| All AI calls through one OpenAI-compatible adapter | [ADR 0004](adr/0004-openai-compatible-ai-client.md) |
