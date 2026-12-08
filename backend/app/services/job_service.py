from __future__ import annotations

import time
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.job import Application, CandidateSkill, Job, JobSkill, SavedJob
from app.models.user import CandidateProfile, UserPreference
from app.ranking.scorer import score_and_explain_job
from app.retrieval.hybrid import RetrievalCandidate, retrieve_jobs
from app.schemas.job import (
    CompanyRead,
    JobDetail,
    JobSummary,
    SearchRequest,
    SearchResponse,
)


def load_candidate_context(
    db: Session,
    user_id: int | None,
) -> tuple[CandidateProfile | None, list[str], UserPreference | None, set[int], dict[int, str]]:
    """Fetch user profile, skill names, preferences, saved job IDs, and application statuses."""
    if user_id is None:
        return None, [], None, set(), {}

    profile = db.scalar(
        select(CandidateProfile)
        .where(CandidateProfile.user_id == user_id)
        .options(selectinload(CandidateProfile.candidate_skills).selectinload(CandidateSkill.skill))
    )
    cand_skills = (
        [cs.skill.name for cs in profile.candidate_skills if cs.skill]
        if profile
        else []
    )
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    saved_ids = {
        int(row[0])
        for row in db.execute(select(SavedJob.job_id).where(SavedJob.user_id == user_id)).all()
    }
    app_rows = db.execute(
        select(Application.job_id, Application.status).where(Application.user_id == user_id)
    ).all()
    app_map = {int(jid): str(status) for jid, status in app_rows}
    return profile, cand_skills, pref, saved_ids, app_map


def serialize_job_summary(
    *,
    job: Job,
    candidate_skills: list[str],
    profile: CandidateProfile | None,
    preference: UserPreference | None,
    saved_ids: set[int],
    app_map: dict[int, str],
    retrieval_candidate: RetrievalCandidate | None = None,
) -> JobSummary:
    skills = [js.skill.name for js in job.job_skills if js.skill]
    breakdown, matched, missing, explanation = score_and_explain_job(
        job=job,
        candidate_skills=candidate_skills,
        profile=profile,
        preference=preference,
        retrieval_candidate=retrieval_candidate,
    )
    return JobSummary(
        id=job.id,
        source=job.source,
        external_id=job.external_id,
        title=job.title,
        company=CompanyRead.model_validate(job.company),
        location=job.location,
        employment_type=job.employment_type,
        work_mode=job.work_mode,
        experience_required=job.experience_required,
        experience_level=job.experience_level,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        original_url=job.original_url,
        is_demo_data=job.is_demo_data,
        posted_at=job.posted_at,
        skills=skills,
        matched_skills=matched,
        missing_skills=missing,
        match_score=breakdown.final_score,
        score_breakdown=breakdown,
        explanation=explanation,
        is_saved=job.id in saved_ids,
        application_status=app_map.get(job.id),
    )


def fetch_jobs_map(db: Session, job_ids: Iterable[int]) -> dict[int, Job]:
    ids = list(job_ids)
    if not ids:
        return {}
    stmt = (
        select(Job)
        .where(Job.id.in_(ids))
        .options(
            selectinload(Job.company),
            selectinload(Job.job_skills).selectinload(JobSkill.skill),
        )
    )
    return {j.id: j for j in db.scalars(stmt).all()}


def execute_search(
    db: Session,
    req: SearchRequest,
    user_id: int | None = None,
) -> SearchResponse:
    t0 = time.perf_counter()
    profile, cand_skills, pref, saved_ids, app_map = load_candidate_context(db, user_id)

    retrieval = retrieve_jobs(db, req, pool_size=max(60, req.limit + req.offset))
    cand_map = {c.job_id: c for c in retrieval.candidates}

    # Fetch jobs for top retrieval candidates (bounded to keep scoring fast)
    candidate_ids = [c.job_id for c in retrieval.candidates[:100]]
    jobs_by_id = fetch_jobs_map(db, candidate_ids)

    summaries: list[JobSummary] = []
    for jid in candidate_ids:
        job = jobs_by_id.get(jid)
        if not job:
            continue
        summaries.append(
            serialize_job_summary(
                job=job,
                candidate_skills=cand_skills,
                profile=profile,
                preference=pref,
                saved_ids=saved_ids,
                app_map=app_map,
                retrieval_candidate=cand_map.get(jid),
            )
        )

    # Sort according to requested mode / sort_by
    if req.sort_by == "recent":
        summaries.sort(key=lambda s: s.posted_at, reverse=True)
    elif req.sort_by == "salary_desc":
        summaries.sort(key=lambda s: (s.salary_max or -1, s.match_score or 0.0), reverse=True)
    elif req.mode == "personalized" or req.sort_by == "match":
        summaries.sort(key=lambda s: (s.match_score or 0.0), reverse=True)
    # else keep retrieval order (keyword / semantic / hybrid RRF)

    paged = summaries[req.offset : req.offset + req.limit]
    total_ms = round((time.perf_counter() - t0) * 1000, 2)

    return SearchResponse(
        query=req.query,
        mode=req.mode,
        items=paged,
        total=len(summaries) if req.query.strip() else retrieval.total_eligible,
        latency_ms=total_ms,
        pipeline_stages=retrieval.stages,
        retrieval_explanation=retrieval.explanation,
    )


def get_job_detail_service(
    db: Session,
    job_id: int,
    user_id: int | None = None,
) -> JobDetail | None:
    job = db.scalar(
        select(Job)
        .where(Job.id == job_id)
        .options(
            selectinload(Job.company),
            selectinload(Job.job_skills).selectinload(JobSkill.skill),
        )
    )
    if job is None:
        return None

    profile, cand_skills, pref, saved_ids, app_map = load_candidate_context(db, user_id)
    summary = serialize_job_summary(
        job=job,
        candidate_skills=cand_skills,
        profile=profile,
        preference=pref,
        saved_ids=saved_ids,
        app_map=app_map,
    )

    # Retrieve similar jobs using semantic search on title + skills
    skills_str = ", ".join(summary.skills[:5])
    sim_query = f"{job.title} {skills_str}"
    sim_resp = execute_search(
        db,
        SearchRequest(query=sim_query, mode="hybrid", limit=5, offset=0),
        user_id=user_id,
    )
    similar = [item for item in sim_resp.items if item.id != job.id][:4]

    return JobDetail(
        **summary.model_dump(),
        description=job.description,
        responsibilities=job.responsibilities or [],
        requirements=job.requirements or [],
        similar_jobs=similar,
    )
