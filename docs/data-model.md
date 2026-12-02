# DocMate — Data model (M1)

M1 creates only the tables needed for **auth, workspaces, upload and ask**. Quiz, agent, dashboard and webhook tables come in later milestones (see `docmate.md` §11).

```mermaid
erDiagram
    users ||--o{ auth_identities : "signs in with"
    users ||--o{ memberships : has
    workspaces ||--o{ memberships : has
    workspaces ||--o{ files : owns
    files ||--o{ file_versions : "has versions"
    file_versions ||--o{ datasets : "tables / sheets"
    file_versions ||--o{ chunks : "text pieces"
    workspaces ||--o{ outbox_events : emits

    users { uuid id PK
        text email UK
        text name
        text avatar_url
        timestamptz created_at }
    auth_identities { uuid id PK
        uuid user_id FK
        text provider
        text subject }
    workspaces { uuid id PK
        text name
        text slug UK
        jsonb settings }
    memberships { uuid workspace_id FK
        uuid user_id FK
        text role }
    files { uuid id PK
        uuid workspace_id FK
        text name
        text kind
        uuid current_version_id
        uuid created_by FK
        timestamptz deleted_at }
    file_versions { uuid id PK
        uuid workspace_id FK
        uuid file_id FK
        text s3_key
        bigint size
        text checksum
        text status
        text error }
    datasets { uuid id PK
        uuid workspace_id FK
        uuid file_version_id FK
        text name
        text parquet_s3_key
        bigint row_count
        jsonb profile }
    chunks { uuid id PK
        uuid workspace_id FK
        uuid file_version_id FK
        int ordinal
        text text
        int page
        text section
        vector embedding
        tsvector tsv }
    outbox_events { uuid id PK
        uuid workspace_id FK
        text type
        jsonb payload
        timestamptz published_at }
```

## Rules

- Every tenant table has `workspace_id` (including child tables like `chunks`), so **row-level security** can filter by it directly without joins.
- RLS policy on each tenant table: `workspace_id = current_setting('app.workspace_id')::uuid`. The app sets this per transaction.
- Indexes: `files (workspace_id, created_at desc)`, HNSW on `chunks.embedding` (cosine), GIN on `chunks.tsv`, partial index on `outbox_events (created_at) where published_at is null`.
- Unique: `users.email`, `workspaces.slug`, `(workspace_id, user_id)` on memberships, `(provider, subject)` on auth_identities.
- `files.deleted_at` = soft delete (restore matters). Everything else hard-deletes.
- Embedding size is fixed by the migration (`EMBEDDING_DIM`, default 1536 for `text-embedding-3-small`). Changing models = new migration + re-index.
- `file_versions.status`: `uploading → queued → extracting → indexing → ready | failed`.
