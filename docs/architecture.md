# CareerMatch AI — System Architecture

## Overview

CareerMatch AI is a full-stack job discovery, hybrid retrieval, personalized ranking, and tool-calling agent platform.

```mermaid
flowchart LR
    UI["React + TypeScript Workspace<br/>(Vite + TanStack Query)"] -->|REST + SSE| API["FastAPI Backend<br/>(/api/v1/*, /health)"]
    API --> AUTH["JWT + Demo Auth<br/>(bcrypt, slowapi)"]
    API --> RET["Hybrid Retrieval Engine"]
    RET --> BM25["BM25Okapi Index<br/>(rank-bm25)"]
    RET --> VEC["Vector Similarity<br/>(pgvector HNSW / Float Array)"]
    RET --> RRF["Reciprocal Rank Fusion (k=60)"]
    RRF --> RANK["5-Factor Personalized Ranker"]
    API --> AGENT["Agent Orchestrator"]
    AGENT --> LLM["Gemini / OpenAI Provider<br/>(+ Deterministic Tool Runner)"]
    AGENT --> TOOLS["10 Allowlisted Pydantic Tools"]
    AGENT --> MEM["Short-Term + Long-Term Memory"]
    API --> DB[("PostgreSQL<br/>18 Normalized Tables")]
    ING["Idempotent Ingestion CLI / API"] --> EMB["all-MiniLM-L6-v2 (384-d)"]
    EMB --> DB
    EVAL["Evaluation Harness<br/>(32 Queries + 12 Agent Cases)"] --> DB
```

## Module Boundaries

- **API Layer** (`backend/app/api/`): Versioned routers (`routes_auth.py`, `routes_jobs.py`, `routes_profile.py`, `routes_agent.py`, `routes_ops.py`) and authorization dependencies (`deps.py`).
- **Retrieval Layer** (`backend/app/retrieval/`): Embedding generation (`embeddings.py`), BM25 lexical corpus (`bm25.py`), vector similarity (`vector_search.py`), and RRF + cross-encoder reranking (`hybrid.py`).
- **Ranking Layer** (`backend/app/ranking/scorer.py`): 5-factor transparent scoring and set-difference skill-gap explanation.
- **Agent & Memory** (`backend/app/agents/`, `backend/app/tools/`, `backend/app/memory/`): Provider-agnostic function calling, allowlisted tool execution, bounded short-term turns, conversation summaries, and user-scoped persistent memories.
- **Ingestion & Evaluation** (`backend/app/ingestion/`, `backend/app/evaluation/`): Content-hashed PostgreSQL upserts and offline/API benchmark suites.
