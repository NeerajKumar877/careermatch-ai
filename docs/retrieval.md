# CareerMatch AI — Retrieval & Ranking Pipeline

## Why Hybrid Retrieval?

1. **Keyword Retrieval (`BM25Okapi`)**: Captures exact lexical tokens such as `C++`, `PostgreSQL`, `FastAPI`, `RTOS`, and `gRPC` using term frequency saturation and inverse document frequency (`backend/app/retrieval/bm25.py`).
2. **Semantic Vector Retrieval (`all-MiniLM-L6-v2`, 384-d)**: Captures conceptual similarity when wording differs — for example matching `"ECE graduate"` to `"Embedded & Systems Software Engineer"` or `"Signal Processing"` (`backend/app/retrieval/embeddings.py`, `backend/app/retrieval/vector_search.py`).
3. **Reciprocal Rank Fusion (RRF)**: Combines lexical and semantic rankings without requiring fragile raw-score calibration:
   `score(d) = sum(1 / (k + rank_i(d)))` with `k = 60` (`compute_rrf` in `backend/app/retrieval/hybrid.py`).

## Hard Eligibility Filters vs. Soft Preferences

- **Hard filters** (`get_eligible_job_ids` in `backend/app/retrieval/hybrid.py`): Active status, location substring, employment type, work mode, max experience, minimum known salary, and required skills are enforced in PostgreSQL **before** fusion.
- When `pgvector` is installed, filtered vector queries either run exact `<=>` over eligible IDs (for pools <= 500) or overfetch `max(top_k * 4, 150)` HNSW candidates before post-filtering so approximate search does not silently drop eligible jobs.

## Transparent Personalized Ranking Formula

Implemented in `score_and_explain_job` (`backend/app/ranking/scorer.py`):

`final_score = 0.40 * retrieval_score + 0.30 * skill_coverage + 0.15 * experience_compatibility + 0.10 * preference_alignment + 0.05 * freshness_score`

- Unknown salaries (`salary_min == None and salary_max == None`) receive a neutral `0.5` preference check rather than `0.0`.
- Missing skills are computed via set difference (`compute_skill_gap`).
- Scores are presented as alignment indicators (0–100), never as probability of being hired.
