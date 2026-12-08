from __future__ import annotations

import re
import threading
from dataclasses import dataclass

from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.job import Job, JobSkill

TOKEN_PATTERN = re.compile(r"[a-z0-9][a-z0-9+#./-]*")


def tokenize_tech_text(text: str) -> list[str]:
    """Lowercase tokenizer preserving technical symbols like c++, c#, node.js, ci/cd."""
    return TOKEN_PATTERN.findall(text.lower())


@dataclass
class BM25CorpusDoc:
    job_id: int
    tokens: list[str]


class BM25IndexManager:
    """Thread-safe local BM25Okapi index over active PostgreSQL job postings."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._job_ids: list[int] = []
        self._bm25: BM25Okapi | None = None

    @property
    def corpus_size(self) -> int:
        with self._lock:
            return len(self._job_ids)

    def rebuild(self, db: Session) -> int:
        stmt = (
            select(Job)
            .where(Job.is_active.is_(True))
            .options(
                selectinload(Job.company),
                selectinload(Job.job_skills).selectinload(JobSkill.skill),
            )
            .order_by(Job.id)
        )
        jobs = db.scalars(stmt).all()

        job_ids: list[int] = []
        tokenized_docs: list[list[str]] = []

        for job in jobs:
            skill_names = [js.skill.name for js in job.job_skills if js.skill]
            text = " ".join(
                [
                    job.title,
                    job.title,  # slight boost for title matches
                    job.company.name if job.company else "",
                    job.location,
                    job.work_mode,
                    job.employment_type,
                    job.experience_level,
                    " ".join(skill_names),
                    " ".join(skill_names),
                    job.description,
                    " ".join(job.responsibilities or []),
                    " ".join(job.requirements or []),
                ]
            )
            tokens = tokenize_tech_text(text)
            if not tokens:
                tokens = ["job"]
            job_ids.append(job.id)
            tokenized_docs.append(tokens)

        with self._lock:
            self._job_ids = job_ids
            self._bm25 = BM25Okapi(tokenized_docs) if tokenized_docs else None
            return len(self._job_ids)

    def ensure_built(self, db: Session) -> None:
        with self._lock:
            if self._bm25 is not None:
                return
        self.rebuild(db)

    def search(
        self,
        db: Session,
        query: str,
        eligible_job_ids: set[int] | None = None,
        top_k: int = 50,
    ) -> list[tuple[int, float]]:
        self.ensure_built(db)
        query_tokens = tokenize_tech_text(query)
        if not query_tokens:
            return []

        with self._lock:
            if self._bm25 is None or not self._job_ids:
                return []
            scores = self._bm25.get_scores(query_tokens)
            paired: list[tuple[int, float]] = []
            for job_id, score in zip(self._job_ids, scores):
                if eligible_job_ids is not None and job_id not in eligible_job_ids:
                    continue
                if score > 0:
                    paired.append((job_id, float(score)))

        paired.sort(key=lambda item: item[1], reverse=True)
        return paired[:top_k]


bm25_index = BM25IndexManager()
