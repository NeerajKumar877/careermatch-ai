from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.evaluation.metrics import (
    mean_reciprocal_rank,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from app.models.job import Company, Job, JobSkill, Skill
from app.models.user import CandidateProfile, UserPreference
from app.ranking.scorer import compute_skill_gap, score_and_explain_job
from app.retrieval.bm25 import bm25_index
from app.retrieval.hybrid import RetrievalCandidate, compute_rrf


def test_compute_rrf_formula():
    bm25_list = [(10, 5.2), (20, 4.1), (30, 3.0)]
    vec_list = [(20, 0.91), (40, 0.85), (10, 0.72)]
    merged = compute_rrf([bm25_list, vec_list], k=60)

    scores = dict(merged)
    # doc 20: rank 2 in bm25 + rank 1 in vec -> 1/62 + 1/61
    # doc 10: rank 1 in bm25 + rank 3 in vec -> 1/61 + 1/63
    assert scores[20] > scores[10]
    assert round(scores[20], 8) == round((1 / 62) + (1 / 61), 8)
    assert round(scores[10], 8) == round((1 / 61) + (1 / 63), 8)


def test_skill_gap_detection():
    matched, missing, coverage = compute_skill_gap(
        ["Python", "PostgreSQL", "Docker", "Kubernetes"],
        ["python", "SQL", "docker"],
    )
    assert matched == ["Python", "Docker"]
    assert missing == ["PostgreSQL", "Kubernetes"]
    assert coverage == 0.5


def test_personalized_ranking_and_unknown_salary():
    comp = Company(id=1, name="TestCo", company_stage="seed")
    now = datetime.now(timezone.utc)
    job = Job(
        id=1,
        source="test",
        external_id="T1",
        company_id=1,
        title="Backend Python Engineer",
        description="Build FastAPI services",
        responsibilities=[],
        requirements=[],
        location="Bangalore",
        employment_type="full-time",
        work_mode="remote",
        experience_required=0.0,
        experience_level="fresher",
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        is_demo_data=True,
        content_hash="abc",
        is_active=True,
        posted_at=now - timedelta(days=1),
    )
    job.company = comp
    sk1 = Skill(id=1, name="Python", normalized_name="python")
    sk2 = Skill(id=2, name="PostgreSQL", normalized_name="postgresql")
    job.job_skills = [
        JobSkill(job_id=1, skill_id=1, skill=sk1),
        JobSkill(job_id=1, skill_id=2, skill=sk2),
    ]

    profile = CandidateProfile(user_id=1, experience_years=0.5, experience_level="fresher")
    pref = UserPreference(
        user_id=1,
        preferred_locations=["Bangalore"],
        preferred_roles=["Backend"],
        work_modes=["remote"],
        min_salary=1000000,
    )
    rc = RetrievalCandidate(job_id=1, retrieval_score=0.9)

    breakdown, matched, missing, explanation = score_and_explain_job(
        job=job,
        candidate_skills=["Python", "PostgreSQL"],
        profile=profile,
        preference=pref,
        retrieval_candidate=rc,
        now=now,
    )
    assert matched == ["Python", "PostgreSQL"]
    assert missing == []
    assert breakdown.skill_coverage == 1.0
    # Unknown salary should be treated neutrally (0.5), NOT 0.0
    assert breakdown.preference_alignment > 0.75
    assert "Compensation not disclosed" in explanation


def test_evaluation_metrics_math():
    retrieved = ["J1", "J2", "J3", "J4", "J5"]
    relevant = {"J2", "J4", "J9"}
    graded = {"J2": 2, "J4": 1, "J9": 2}

    assert precision_at_k(retrieved, relevant, 4) == 0.5
    assert recall_at_k(retrieved, relevant, 4) == round(2 / 3, 4)
    assert mean_reciprocal_rank(retrieved, relevant) == 0.5
    ndcg = ndcg_at_k(retrieved, graded, 4)
    assert 0.0 < ndcg <= 1.0


def test_bm25_preserves_tech_tokens(db_session):
    from app.ingestion.pipeline import ingest_job_records

    ingest_job_records(
        db_session,
        [
            {
                "source": "unit_test",
                "external_id": "CPP-1",
                "title": "C++ Embedded Linux Engineer",
                "company": {"name": "SiliconUnit"},
                "description": "Low-latency C++ and PostgreSQL telemetry engine.",
                "location": "Delhi",
                "employment_type": "full-time",
                "work_mode": "hybrid",
                "experience_required": 0.0,
                "skills": ["C++", "Linux", "PostgreSQL"],
            }
        ],
        source_label="unit_test",
    )
    hits = bm25_index.search(db_session, "C++ PostgreSQL", top_k=5)
    assert len(hits) >= 1
