from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.job import Application, Job, JobInteraction, SavedJob
from app.models.user import User
from app.schemas.job import (
    ApplicationCreate,
    ApplicationRead,
    ApplicationUpdate,
    JobDetail,
    JobListResponse,
    SavedJobCreate,
    SavedJobRead,
    SearchRequest,
    SearchResponse,
)
from app.services.job_service import (
    execute_search,
    fetch_jobs_map,
    get_job_detail_service,
    load_candidate_context,
    serialize_job_summary,
)

router = APIRouter(prefix="/api/v1", tags=["jobs"])


@router.get("/jobs", response_model=JobListResponse)
def list_jobs(
    query: str = "",
    mode: str = Query(default="hybrid", pattern="^(keyword|semantic|hybrid|personalized)$"),
    location: str | None = None,
    employment_type: str | None = None,
    work_mode: str | None = None,
    max_experience: float | None = Query(default=None, ge=0, le=30),
    min_salary: int | None = Query(default=None, ge=0),
    skills: str | None = None,
    sort_by: str = Query(default="relevance", pattern="^(relevance|recent|salary_desc|match)$"),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    cursor: int | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    effective_offset = cursor if cursor is not None else offset
    skill_list = [s.strip() for s in skills.split(",") if s.strip()] if skills else []
    req = SearchRequest(
        query=query,
        mode=mode,  # type: ignore[arg-type]
        location=location,
        employment_type=employment_type,
        work_mode=work_mode,
        max_experience=max_experience,
        min_salary=min_salary,
        skills=skill_list,
        sort_by=sort_by,  # type: ignore[arg-type]
        limit=limit,
        offset=effective_offset,
    )
    res = execute_search(db, req, user_id=current_user.id if current_user else None)
    next_cursor = effective_offset + limit if (effective_offset + len(res.items)) < res.total else None
    return JobListResponse(
        items=res.items,
        total=res.total,
        limit=limit,
        offset=effective_offset,
        next_cursor=next_cursor,
        latency_ms=res.latency_ms,
    )


@router.get("/jobs/{job_id}", response_model=JobDetail)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    detail = get_job_detail_service(db, job_id, user_id=current_user.id if current_user else None)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if current_user is not None:
        db.add(JobInteraction(user_id=current_user.id, job_id=job_id, action="view"))
        db.commit()
    return detail


@router.post("/search", response_model=SearchResponse)
def search_jobs_endpoint(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    return execute_search(db, payload, user_id=current_user.id if current_user else None)


@router.post("/recommendations", response_model=SearchResponse)
def recommend_jobs_endpoint(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    t0 = time.perf_counter()
    profile, cand_skills, pref, _saved, _apps = load_candidate_context(db, current_user.id)
    query = payload.query.strip()
    if not query:
        parts: list[str] = []
        if pref and pref.preferred_roles:
            parts.extend(pref.preferred_roles[:3])
        if profile and profile.degree_field:
            parts.append(profile.degree_field)
        if cand_skills:
            parts.extend(cand_skills[:5])
        query = " ".join(parts).strip() or "software engineer"

    rec_req = payload.model_copy(update={"query": query, "mode": "personalized", "sort_by": "match"})
    res = execute_search(db, rec_req, user_id=current_user.id)
    res.latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    return res


@router.get("/saved-jobs", response_model=list[SavedJobRead])
def list_saved_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.scalars(
        select(SavedJob)
        .where(SavedJob.user_id == current_user.id)
        .order_by(SavedJob.created_at.desc())
    ).all()
    jobs_map = fetch_jobs_map(db, [r.job_id for r in rows])
    profile, cand_skills, pref, saved_ids, app_map = load_candidate_context(db, current_user.id)
    out: list[SavedJobRead] = []
    for r in rows:
        job = jobs_map.get(r.job_id)
        if not job:
            continue
        out.append(
            SavedJobRead(
                id=r.id,
                job_id=r.job_id,
                created_at=r.created_at,
                job=serialize_job_summary(
                    job=job,
                    candidate_skills=cand_skills,
                    profile=profile,
                    preference=pref,
                    saved_ids=saved_ids,
                    app_map=app_map,
                ),
            )
        )
    return out


@router.post("/saved-jobs", response_model=SavedJobRead, status_code=status.HTTP_201_CREATED)
def save_job_endpoint(
    payload: SavedJobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.scalar(select(Job).where(Job.id == payload.job_id))
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    existing = db.scalar(
        select(SavedJob).where(
            SavedJob.user_id == current_user.id,
            SavedJob.job_id == payload.job_id,
        )
    )
    if not existing:
        existing = SavedJob(user_id=current_user.id, job_id=payload.job_id)
        db.add(existing)
        db.add(JobInteraction(user_id=current_user.id, job_id=payload.job_id, action="save"))
        db.commit()
        db.refresh(existing)

    jobs_map = fetch_jobs_map(db, [payload.job_id])
    profile, cand_skills, pref, saved_ids, app_map = load_candidate_context(db, current_user.id)
    return SavedJobRead(
        id=existing.id,
        job_id=existing.job_id,
        created_at=existing.created_at,
        job=serialize_job_summary(
            job=jobs_map[payload.job_id],
            candidate_skills=cand_skills,
            profile=profile,
            preference=pref,
            saved_ids=saved_ids,
            app_map=app_map,
        ),
    )


@router.delete("/saved-jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def unsave_job_endpoint(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    saved = db.scalar(
        select(SavedJob).where(SavedJob.user_id == current_user.id, SavedJob.job_id == job_id)
    )
    if saved:
        db.delete(saved)
        db.commit()


@router.get("/applications", response_model=list[ApplicationRead])
def list_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.scalars(
        select(Application)
        .where(Application.user_id == current_user.id)
        .order_by(Application.updated_at.desc())
    ).all()
    jobs_map = fetch_jobs_map(db, [r.job_id for r in rows])
    profile, cand_skills, pref, saved_ids, app_map = load_candidate_context(db, current_user.id)
    out: list[ApplicationRead] = []
    for r in rows:
        job = jobs_map.get(r.job_id)
        if not job:
            continue
        out.append(
            ApplicationRead(
                id=r.id,
                job_id=r.job_id,
                status=r.status,
                notes=r.notes,
                applied_at=r.applied_at,
                created_at=r.created_at,
                updated_at=r.updated_at,
                job=serialize_job_summary(
                    job=job,
                    candidate_skills=cand_skills,
                    profile=profile,
                    preference=pref,
                    saved_ids=saved_ids,
                    app_map=app_map,
                ),
            )
        )
    return out


@router.post("/applications", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def upsert_application(
    payload: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.scalar(select(Job).where(Job.id == payload.job_id))
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    app_row = db.scalar(
        select(Application).where(
            Application.user_id == current_user.id,
            Application.job_id == payload.job_id,
        )
    )
    now = datetime.now(timezone.utc)
    if app_row is None:
        app_row = Application(
            user_id=current_user.id,
            job_id=payload.job_id,
            status=payload.status,
            notes=payload.notes,
            applied_at=now if payload.status == "applied" else None,
        )
        db.add(app_row)
    else:
        app_row.status = payload.status
        if payload.notes is not None:
            app_row.notes = payload.notes
        if payload.status == "applied" and app_row.applied_at is None:
            app_row.applied_at = now
    db.commit()
    db.refresh(app_row)

    jobs_map = fetch_jobs_map(db, [payload.job_id])
    profile, cand_skills, pref, saved_ids, app_map = load_candidate_context(db, current_user.id)
    return ApplicationRead(
        id=app_row.id,
        job_id=app_row.job_id,
        status=app_row.status,
        notes=app_row.notes,
        applied_at=app_row.applied_at,
        created_at=app_row.created_at,
        updated_at=app_row.updated_at,
        job=serialize_job_summary(
            job=jobs_map[payload.job_id],
            candidate_skills=cand_skills,
            profile=profile,
            preference=pref,
            saved_ids=saved_ids,
            app_map=app_map,
        ),
    )


@router.patch("/applications/{app_id}", response_model=ApplicationRead)
def update_application(
    app_id: int,
    payload: ApplicationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app_row = db.scalar(
        select(Application).where(Application.id == app_id, Application.user_id == current_user.id)
    )
    if app_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    if payload.status is not None:
        app_row.status = payload.status
        if payload.status == "applied" and app_row.applied_at is None:
            app_row.applied_at = datetime.now(timezone.utc)
    if payload.notes is not None:
        app_row.notes = payload.notes
    db.commit()
    db.refresh(app_row)

    jobs_map = fetch_jobs_map(db, [app_row.job_id])
    profile, cand_skills, pref, saved_ids, app_map = load_candidate_context(db, current_user.id)
    return ApplicationRead(
        id=app_row.id,
        job_id=app_row.job_id,
        status=app_row.status,
        notes=app_row.notes,
        applied_at=app_row.applied_at,
        created_at=app_row.created_at,
        updated_at=app_row.updated_at,
        job=serialize_job_summary(
            job=jobs_map[app_row.job_id],
            candidate_skills=cand_skills,
            profile=profile,
            preference=pref,
            saved_ids=saved_ids,
            app_map=app_map,
        ),
    )
