from __future__ import annotations

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.database import uses_pgvector_embedding_column
from app.models.job import Job
from app.retrieval.embeddings import embedding_service


def vector_search_jobs(
    db: Session,
    query: str,
    eligible_job_ids: set[int] | None = None,
    top_k: int = 50,
) -> tuple[list[tuple[int, float]], str]:
    """Perform semantic cosine-similarity retrieval over active jobs.

    Uses native pgvector `<=>` cosine distance (backed by HNSW index) when the
    jobs.embedding column is a pgvector type. Otherwise, fetches active/eligible
    stored float arrays from PostgreSQL and computes exact cosine similarity in NumPy.
    """
    if not query.strip():
        return [], "skipped_empty_query"

    query_vec = embedding_service.embed_query(query)

    if uses_pgvector_embedding_column(db):
        # Overfetch when structured filters restrict the eligible set so approximate HNSW
        # does not silently drop eligible candidates.
        overfetch = max(top_k * 4, 150) if eligible_job_ids is not None else top_k
        vec_literal = "[" + ",".join(f"{x:.7f}" for x in query_vec) + "]"

        if eligible_job_ids is not None:
            if not eligible_job_ids:
                return [], "postgres_pgvector_hnsw"
            # When filtered pool is small/moderate, exact cosine distance over eligible IDs
            # guarantees zero missed matches from HNSW pre-filtering.
            if len(eligible_job_ids) <= 500:
                rows = db.execute(
                    text(
                        """
                        SELECT id, 1 - (embedding <=> CAST(:q AS vector)) AS similarity
                        FROM jobs
                        WHERE is_active = TRUE
                          AND embedding IS NOT NULL
                          AND id = ANY(:ids)
                        ORDER BY embedding <=> CAST(:q AS vector)
                        LIMIT :lim
                        """
                    ),
                    {"q": vec_literal, "ids": list(eligible_job_ids), "lim": top_k},
                ).all()
                return [(int(r[0]), max(0.0, float(r[1]))) for r in rows], "postgres_pgvector_exact_filtered"

        rows = db.execute(
            text(
                """
                SELECT id, 1 - (embedding <=> CAST(:q AS vector)) AS similarity
                FROM jobs
                WHERE is_active = TRUE
                  AND embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:q AS vector)
                LIMIT :lim
                """
            ),
            {"q": vec_literal, "lim": overfetch},
        ).all()

        results: list[tuple[int, float]] = []
        for row_id, sim in rows:
            jid = int(row_id)
            if eligible_job_ids is not None and jid not in eligible_job_ids:
                continue
            results.append((jid, max(0.0, float(sim))))
            if len(results) >= top_k:
                break
        return results, "postgres_pgvector_hnsw"

    # Fallback when pgvector extension is not installed on local PostgreSQL
    stmt = select(Job.id, Job.embedding).where(
        Job.is_active.is_(True),
        Job.embedding.is_not(None),
    )
    if eligible_job_ids is not None:
        if not eligible_job_ids:
            return [], "postgres_array_exact_cosine"
        stmt = stmt.where(Job.id.in_(eligible_job_ids))

    rows = db.execute(stmt).all()
    if not rows:
        return [], "postgres_array_exact_cosine"

    q_arr = np.asarray(query_vec, dtype=np.float32)
    q_norm = float(np.linalg.norm(q_arr))
    if q_norm == 0.0:
        return [], "postgres_array_exact_cosine"
    q_arr = q_arr / q_norm

    ids: list[int] = []
    mats: list[list[float]] = []
    for jid, emb in rows:
        if emb and len(emb) == len(query_vec):
            ids.append(int(jid))
            mats.append(emb)

    if not mats:
        return [], "postgres_array_exact_cosine"

    mat = np.asarray(mats, dtype=np.float32)
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    sims = (mat / norms) @ q_arr

    scored = [(ids[i], max(0.0, float(sims[i]))) for i in range(len(ids))]
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k], "postgres_array_exact_cosine"
