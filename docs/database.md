# CareerMatch AI — Database Design

## Relational Schema (18 Tables)

Migrations live in `backend/alembic/versions/0001_initial_schema.py` and ORM models in `backend/app/models/`.

```mermaid
erDiagram
    users ||--o| candidate_profiles : has
    users ||--o| user_preferences : has
    users ||--o{ saved_jobs : bookmarks
    users ||--o{ applications : tracks
    users ||--o{ conversations : owns
    users ||--o{ user_memories : stores
    users ||--o{ tool_execution_logs : audits
    users ||--o{ job_interactions : logs

    companies ||--o{ jobs : posts
    jobs ||--o{ job_skills : requires
    skills ||--o{ job_skills : tagged_in
    candidate_profiles ||--o{ candidate_skills : possesses
    skills ||--o{ candidate_skills : listed_in

    jobs ||--o{ saved_jobs : saved_as
    jobs ||--o{ applications : applied_to
    jobs ||--o{ job_interactions : viewed_in

    conversations ||--o{ messages : contains
    conversations ||--o{ tool_execution_logs : traces

    evaluation_runs ||--o{ evaluation_results : records
```

## Indexes & Vector Storage

- Unique composite constraint `(source, external_id)` on `jobs` enables idempotent upserts.
- Partial index `ix_jobs_active_posted_at` indexes `posted_at DESC WHERE is_active = true`.
- When PostgreSQL has the `pgvector` extension installed (such as `pgvector/pgvector:pg16` in `docker-compose.yml`), migration `0001_initial` creates `embedding vector(384)` and an HNSW index `USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)`.
- On local PostgreSQL installations without `pgvector` compiled (e.g. Windows PG 19), the migration cleanly stores `embedding double precision[]` and `vector_search_jobs` computes exact NumPy cosine similarity over PostgreSQL-stored vectors.
