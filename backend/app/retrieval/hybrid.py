from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.job import Job, JobSkill, Skill
from app.retrieval.bm25 import bm25_index
from app.retrieval.vector_search import vector_search_jobs
from app.schemas.job import SearchDebugStage, SearchRequest


class CrossEncoderReranker:
    """Optional lazy-loaded cross-encoder reranker over top candidates."""

    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()

    def _get_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import CrossEncoder

                    model_name = get_settings().cross_encoder_model_name
                    self._model = CrossEncoder(model_name)
        return self._model

    def rerank(self, query: str, jobs: list[Job], top_n: int = 25) -> dict[int, float]:
        if not jobs or not query.strip():
            return {}
        subset = jobs[:top_n]
        pairs = [
            (
                query,
                f"{job.title} at {job.company.name if job.company else ''}. "
                f"Skills: {', '.join(js.skill.name for js in job.job_skills if js.skill)}. "
                f"{job.description[:400]}",
            )
            for job in subset
        ]
        model = self._get_model()
        raw_scores = model.predict(pairs)
        # Sigmoid normalize logits to [0, 1] for transparent display
        scores: dict[int, float] = {}
        for job, raw in zip(subset, raw_scores):
            val = float(raw)
            norm = 1.0 / (1.0 + pow(2.718281828, -val))
            scores[job.id] = round(norm, 4)
        return scores


cross_encoder_reranker = CrossEncoderReranker()


@dataclass
class RetrievalCandidate:
    job_id: int
    bm25_score: float | None = None
    semantic_similarity: float | None = None
    rrf_score: float | None = None
    cross_encoder_score: float | None = None
    retrieval_score: float = 0.0


@dataclass
class RetrievalResult:
    candidates: list[RetrievalCandidate]
    total_eligible: int
    stages: list[SearchDebugStage] = field(default_factory=list)
    vector_backend: str = ""
    explanation: str = ""


def compute_rrf(
    ranked_lists: list[list[tuple[int, float]]],
    k: int = 60,
) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion: score(d) = sum(1 / (k + rank_i(d))) with 1-based ranks."""
    scores: dict[int, float] = {}
    for ranked in ranked_lists:
        for rank_idx, (doc_id, _raw_score) in enumerate(ranked, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank_idx)
    merged = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return merged


def get_eligible_job_ids(db: Session, req: SearchRequest) -> set[int]:
    """Apply hard structured eligibility filters consistently in PostgreSQL."""
    stmt = select(Job.id).where(Job.is_active.is_(True))

    if req.location:
        stmt = stmt.where(func.lower(Job.location).contains(req.location.strip().lower()))
    if req.employment_type:
        stmt = stmt.where(func.lower(Job.employment_type) == req.employment_type.strip().lower())
    if req.work_mode:
        stmt = stmt.where(func.lower(Job.work_mode) == req.work_mode.strip().lower())
    if req.max_experience is not None:
        stmt = stmt.where(Job.experience_required <= req.max_experience)
    if req.min_salary is not None:
        # Unknown salary is NOT treated as 0, but hard min_salary filter requires known salary >= min_salary
        stmt = stmt.where(Job.salary_max.is_not(None), Job.salary_max >= req.min_salary)

    candidate_ids = {int(row[0]) for row in db.execute(stmt).all()}

    if req.skills and candidate_ids:
        wanted = {s.strip().lower() for s in req.skills if s.strip()}
        if wanted:
            skill_rows = db.execute(
                select(JobSkill.job_id, func.lower(Skill.name))
                .join(Skill, Skill.id == JobSkill.skill_id)
                .where(JobSkill.job_id.in_(candidate_ids))
            ).all()
            job_skill_map: dict[int, set[str]] = {}
            for jid, sname in skill_rows:
                job_skill_map.setdefault(int(jid), set()).add(str(sname))
            candidate_ids = {
                jid
                for jid in candidate_ids
                if wanted.issubset(job_skill_map.get(jid, set()))
            }

    return candidate_ids


def _normalize_scores(raw_map: dict[int, float]) -> dict[int, float]:
    if not raw_map:
        return {}
    max_val = max(raw_map.values())
    if max_val <= 0:
        return {k: 0.0 for k in raw_map}
    return {k: round(v / max_val, 4) for k, v in raw_map.items()}


def retrieve_jobs(
    db: Session,
    req: SearchRequest,
    pool_size: int = 60,
) -> RetrievalResult:
    """Execute keyword, semantic, or hybrid (RRF) retrieval over eligible jobs."""
    settings = get_settings()
    stages: list[SearchDebugStage] = []

    t0 = time.perf_counter()
    eligible_ids = get_eligible_job_ids(db, req)
    filter_ms = round((time.perf_counter() - t0) * 1000, 2)
    stages.append(
        SearchDebugStage(
            stage="hard_eligibility_filters",
            candidate_count=len(eligible_ids),
            latency_ms=filter_ms,
            notes="Applied active status, location, employment_type, work_mode, experience, salary, and skill constraints in PostgreSQL.",
        )
    )

    if not eligible_ids:
        return RetrievalResult(
            candidates=[],
            total_eligible=0,
            stages=stages,
            explanation="No active jobs matched the hard eligibility filters.",
        )

    query = req.query.strip()
    if not query:
        # Browse mode without query: return eligible jobs ordered by recency
        t_browse = time.perf_counter()
        rows = db.execute(
            select(Job.id)
            .where(Job.id.in_(eligible_ids))
            .order_by(Job.posted_at.desc(), Job.id.desc())
            .limit(max(pool_size, req.limit + req.offset))
        ).all()
        browse_ms = round((time.perf_counter() - t_browse) * 1000, 2)
        stages.append(
            SearchDebugStage(
                stage="browse_recency",
                candidate_count=len(rows),
                latency_ms=browse_ms,
                notes="No text query supplied; retrieved eligible jobs sorted by posted_at descending.",
            )
        )
        return RetrievalResult(
            candidates=[RetrievalCandidate(job_id=int(r[0]), retrieval_score=1.0) for r in rows],
            total_eligible=len(eligible_ids),
            stages=stages,
            explanation="Browsing eligible jobs without a search query (sorted by recency or selected sort order).",
        )

    bm25_hits: list[tuple[int, float]] = []
    vec_hits: list[tuple[int, float]] = []
    vec_backend = ""

    if req.mode in ("keyword", "hybrid", "personalized"):
        t_bm25 = time.perf_counter()
        bm25_hits = bm25_index.search(db, query, eligible_job_ids=eligible_ids, top_k=pool_size)
        bm25_ms = round((time.perf_counter() - t_bm25) * 1000, 2)
        stages.append(
            SearchDebugStage(
                stage="bm25_keyword_retrieval",
                candidate_count=len(bm25_hits),
                latency_ms=bm25_ms,
                notes="BM25Okapi lexical scoring over active job corpus (title, skills, description, responsibilities).",
            )
        )

    if req.mode in ("semantic", "hybrid", "personalized"):
        t_vec = time.perf_counter()
        vec_hits, vec_backend = vector_search_jobs(
            db, query, eligible_job_ids=eligible_ids, top_k=pool_size
        )
        vec_ms = round((time.perf_counter() - t_vec) * 1000, 2)
        stages.append(
            SearchDebugStage(
                stage="semantic_vector_retrieval",
                candidate_count=len(vec_hits),
                latency_ms=vec_ms,
                notes=f"384-d cosine similarity via {vec_backend} using {settings.embedding_model_name}.",
            )
        )

    bm25_map = {jid: round(score, 4) for jid, score in bm25_hits}
    vec_map = {jid: round(score, 4) for jid, score in vec_hits}

    candidates: list[RetrievalCandidate] = []
    if req.mode == "keyword":
        norm_bm25 = _normalize_scores(bm25_map)
        for jid, raw in bm25_hits:
            candidates.append(
                RetrievalCandidate(
                    job_id=jid,
                    bm25_score=round(raw, 4),
                    retrieval_score=norm_bm25.get(jid, 0.0),
                )
            )
        explanation = (
            "Keyword (BM25) retrieval ranks exact technical term frequency and inverse document frequency, "
            "excelling on explicit stack tokens like C++, PostgreSQL, or FastAPI."
        )
    elif req.mode == "semantic":
        for jid, sim in vec_hits:
            candidates.append(
                RetrievalCandidate(
                    job_id=jid,
                    semantic_similarity=round(sim, 4),
                    retrieval_score=round(max(0.0, min(1.0, sim)), 4),
                )
            )
        explanation = (
            "Semantic vector retrieval embeds the query and job posting into 384-d space, capturing conceptual matches "
            "even when exact keywords differ (e.g., 'ECE graduate' matching embedded or systems roles)."
        )
    else:
        t_rrf = time.perf_counter()
        rrf_merged = compute_rrf([bm25_hits, vec_hits], k=settings.rrf_k)
        rrf_map = {jid: round(score, 6) for jid, score in rrf_merged}
        norm_rrf = _normalize_scores(rrf_map)
        rrf_ms = round((time.perf_counter() - t_rrf) * 1000, 2)
        stages.append(
            SearchDebugStage(
                stage="reciprocal_rank_fusion",
                candidate_count=len(rrf_merged),
                latency_ms=rrf_ms,
                notes=f"Merged BM25 and semantic rankings via RRF (k={settings.rrf_k}).",
            )
        )
        for jid, rrf_val in rrf_merged:
            candidates.append(
                RetrievalCandidate(
                    job_id=jid,
                    bm25_score=bm25_map.get(jid),
                    semantic_similarity=vec_map.get(jid),
                    rrf_score=round(rrf_val, 6),
                    retrieval_score=norm_rrf.get(jid, 0.0),
                )
            )
        explanation = (
            "Hybrid retrieval combines BM25 lexical precision with dense semantic recall via Reciprocal Rank Fusion "
            f"(k={settings.rrf_k}), surfacing jobs that satisfy both exact technical requirements and conceptual intent."
        )

    if req.use_cross_encoder and candidates:
        t_ce = time.perf_counter()
        top_ids = [c.job_id for c in candidates[:25]]
        jobs_for_ce = db.scalars(
            select(Job)
            .where(Job.id.in_(top_ids))
            .options(
                selectinload(Job.company),
                selectinload(Job.job_skills).selectinload(JobSkill.skill),
            )
        ).all()
        job_by_id = {j.id: j for j in jobs_for_ce}
        ordered_jobs = [job_by_id[jid] for jid in top_ids if jid in job_by_id]
        ce_scores = cross_encoder_reranker.rerank(query, ordered_jobs, top_n=25)
        for c in candidates:
            if c.job_id in ce_scores:
                c.cross_encoder_score = ce_scores[c.job_id]
                c.retrieval_score = round(0.5 * c.retrieval_score + 0.5 * ce_scores[c.job_id], 4)
        candidates.sort(key=lambda c: c.retrieval_score, reverse=True)
        ce_ms = round((time.perf_counter() - t_ce) * 1000, 2)
        stages.append(
            SearchDebugStage(
                stage="cross_encoder_rerank",
                candidate_count=len(ce_scores),
                latency_ms=ce_ms,
                notes="Cross-encoder scored query-document pairs for top 25 candidates.",
            )
        )

    return RetrievalResult(
        candidates=candidates,
        total_eligible=len(eligible_ids),
        stages=stages,
        vector_backend=vec_backend,
        explanation=explanation,
    )
