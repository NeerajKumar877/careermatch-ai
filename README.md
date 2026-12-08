# CareerMatch AI

CareerMatch AI is a job discovery and career assistant demo built to demonstrate semantic retrieval, explainable ranking, native LLM tool calling, persistent user memory, and retrieval evaluation. The bundled listings are **synthetic demo data**, clearly marked in the UI and database; Greenhouse and Lever adapters can ingest real public board listings when enabled.

## What works

- FastAPI REST API with OpenAPI docs, SQLAlchemy, Alembic, PostgreSQL, user-scoped auth, profiles, preferences, saved jobs, applications, conversations, and persistent memories.
- Keyword search with BM25, semantic retrieval with 384-dimensional `all-MiniLM-L6-v2` embeddings, and hybrid Reciprocal Rank Fusion (RRF). pgvector cosine/HNSW is used when installed; PostgreSQL arrays and exact cosine similarity are the supported fallback.
- Personalized ranking with a visible breakdown for retrieval (40%), skill coverage (30%), experience fit (15%), preferences (10%), and freshness (5%). Scores describe profile alignment, not hiring probability.
- Gemini and OpenAI native function-calling providers, a bounded, schema-validated tool loop, and a clearly labeled deterministic tool runner when no provider key is configured.
- Idempotent, content-hash-based ingestion; resume PDF preview; search playground; evaluation dashboard; and responsive React/TypeScript frontend.

## Architecture

```mermaid
flowchart LR
  UI[React + TypeScript + Vite] -->|REST / SSE| API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> BM25[BM25Okapi]
  API --> VEC[SentenceTransformer embeddings]
  BM25 --> RRF[Reciprocal Rank Fusion]
  VEC --> RRF
  RRF --> RANK[Personalized ranker]
  API --> AGENT[Tool-calling orchestrator]
  AGENT --> LLM[Gemini or OpenAI]
  AGENT --> TOOLS[Validated backend tools]
  TOOLS --> DB
  API --> MEM[Conversations + user memories]
  EVAL[Retrieval + agent evaluation] --> DB
```

See [docs/architecture.md](docs/architecture.md), [docs/database.md](docs/database.md), [docs/retrieval.md](docs/retrieval.md), and [docs/agent.md](docs/agent.md) for module boundaries and diagrams.

## Database design

The Alembic schema has 18 tables for users, profiles, preferences, jobs, companies, normalized skills, saved jobs, applications, interactions, conversations, messages, user memories, tool traces, ingestion runs, and evaluation runs/results. `(source, external_id)` uniquely identifies an ingested listing. PostgreSQL transactions keep relational data and embeddings together. When pgvector is available the migration creates a cosine HNSW index; otherwise vectors are stored in PostgreSQL arrays and searched with exact cosine similarity.

## Retrieval and ranking

1. Normalize and tokenize the query; apply structured eligibility filters.
2. BM25 scores lexical matches, preserving technical tokens such as `C++`, `C#`, and `Node.js`.
3. SentenceTransformers embeds the query and job text into 384-dimensional vectors; cosine similarity finds semantic matches.
4. RRF combines the two ranked lists: `RRF(job) = Σ 1 / (k + rank(job))`, with `k = 60`.
5. The ranker adds candidate skill coverage, experience fit, preferences, and freshness. It returns matched/missing skills and a factor-level explanation.

## Agent and memory workflow

The agent sends typed tool declarations to the configured provider. Tool arguments are validated against Pydantic input schemas and dispatched only through an allowlist (`search_jobs`, `get_job_details`, `get_candidate_profile`, `recommend_jobs`, `compare_jobs`, `analyze_skill_gap`, `retrieve_user_memory`, `update_user_preferences`, `save_job`, and related helpers). The bounded orchestrator persists messages and tool traces, and grounds job claims in database results. Conversations retain recent turns plus a rolling summary; explicit long-term facts and preferences are stored per user. Preference changes that affect user data require confirmation.

## Evaluation

Evaluation data is inspectable under `data/evaluations/`. The following values were measured on 8 Dec 2026 against 168 synthetic demo jobs, `retrieval_eval.json` (32 queries), and `agent_eval.json` (12 deterministic cases). Retrieval uses `K=10`; latency is local CPU wall time and includes cold model loading for the first semantic queries. These are demo-set measurements, not claims about live job-market performance.

| Mode | Precision@10 | Recall@10 | MRR | NDCG@10 | Mean latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| Keyword | 0.7719 | 0.4813 | 0.8925 | 0.8118 | 34.98 ms |
| Semantic | 0.7781 | 0.4904 | 0.9062 | 0.8079 | 2,889.19 ms |
| Hybrid | 0.7812 | 0.4919 | 0.9245 | 0.8266 | 132.16 ms |
| Personalized | 0.5562 | 0.3425 | 0.7628 | 0.5256 | 138.12 ms |

The deterministic agent suite measured 100% tool-call success, groundedness, structured-output validity, and pass rate across 12 cases; the latest mean case latency was 2,120.70 ms, including cold embedding-model initialization. These scripted tests check tool execution and safety behavior; they do **not** evaluate Gemini/OpenAI answer quality. Personalized metrics are lower on this benchmark because the demo candidate profile is not aligned with all benchmark judgments.

Run fresh measurements from `backend/`:

```powershell
..\.venv\Scripts\python.exe -m app.evaluation.cli --type all --top-k 10
```

## Local setup (Windows PowerShell)

Prerequisites: Python 3.11, Node.js 22, and PostgreSQL (or Docker Desktop). Copy `.env.example` to `.env` if you do not already have a local config. Set `DATABASE_URL` to a PostgreSQL database you can access. `pgvector` is optional; without it the app uses exact cosine search over arrays.

```powershell
# From the repository root
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Push-Location frontend
npm ci
Pop-Location

# Apply schema and load the synthetic demonstration dataset
Push-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m app.ingestion.cli --seed
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

In a second terminal, from the repo root:

```powershell
Push-Location frontend
npm run dev -- --host=127.0.0.1 --port=5173
```

Open the app at **http://127.0.0.1:5173** and API docs at **http://127.0.0.1:8001/docs**. Health is at `http://127.0.0.1:8001/health`. Vite proxies `/api` and `/health` to port 8001.

### Docker Compose

With Docker Desktop running and `.env` configured, `docker compose up --build` starts PostgreSQL with pgvector, the API, and the frontend. Compose applies migrations and seeds on backend startup. Open http://localhost:5173 and http://localhost:8000/docs.

## Environment variables

Required for a non-default local setup:

- `DATABASE_URL`: PostgreSQL SQLAlchemy URL. Compose overrides it for the internal `postgres` service.
- `JWT_SECRET_KEY`: replace the development value before exposing the app beyond localhost.
- `CORS_ORIGINS`: comma-separated frontend origins.

Optional LLM configuration:

- `LLM_PROVIDER=gemini|openai|none`
- `GEMINI_API_KEY` and optional `GEMINI_MODEL` (default `gemini-2.5-flash`), or `OPENAI_API_KEY` and optional `OPENAI_MODEL` (default `gpt-4o-mini`).
- `LLM_TIMEOUT_SECONDS` and `AGENT_MAX_ITERATIONS` bound provider calls and tool loops.

Embedding and retrieval settings include `EMBEDDING_MODEL_NAME`, `EMBEDDING_DIMENSION`, `ENABLE_CROSS_ENCODER`, `RRF_K`, and the `RANKING_WEIGHT_*` values. Optional background processing uses `REDIS_ENABLED`, `REDIS_URL`, `CELERY_BROKER_URL`, and `CELERY_RESULT_BACKEND`. See [.env.example](.env.example) for all defaults. Without an LLM key, search, profiles, saved jobs, deterministic tools, and evaluation continue to work; free-form LLM responses are unavailable.

## Verification snapshot (8 Dec 2026)

- Backend: `10 passed` using `python -m pytest -q` against the isolated `careermatch_test` database.
- Frontend: `npm run build` passed.
- Browser: `npm run test:e2e` passed, including desktop job search/save, save persistence after reload, assistant, saved jobs, profile, preferences, search playground, evaluation, system status, command palette, and mobile navigation. The test captured screenshots under [docs/screenshots](docs/screenshots).
- Database: Alembic at `0001_initial`; 168 seeded demo jobs; ingestion rerun skipped all 168 unchanged rows.
- Retrieval and agent results: see the measured table above. Evaluations are stored in PostgreSQL and can be rerun.

## Screenshots

- [Discover, desktop](docs/screenshots/01-discover-desktop.png)
- [Career Assistant](docs/screenshots/02-career-assistant.png)
- [Search Playground](docs/screenshots/03-search-playground.png)
- [Evaluation Dashboard](docs/screenshots/04-evaluation-dashboard.png)
- [System Status](docs/screenshots/05-system-status.png)
- [Discover, mobile](docs/screenshots/06-discover-mobile.png)

## Known limitations

- All bundled jobs are synthetic demonstration records; use ingestion adapters or JSON import for real job boards.
- The LLM API key is not configured in the current local environment, so the running demo uses the deterministic tool runner. Configure a provider key to demonstrate native provider tool calling.
- The optional Redis/Celery worker is scaffolded, not part of the local MVP runtime. The in-process BM25 index is intended for a modest demo corpus, not millions of dynamic listings.
- The semantic latency measured above includes cold model initialization on this CPU environment. Benchmark warmed runs separately before making deployment capacity claims.
- The local browser verification was performed on the current Windows desktop setup; production deployment and external provider ingestion were not exercised.

