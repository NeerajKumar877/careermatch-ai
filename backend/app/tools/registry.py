from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.memory.service import add_user_memory, get_user_memories
from app.models.agent import ToolExecutionLog
from app.models.job import Job, SavedJob
from app.models.user import User, UserPreference
from app.ranking.scorer import compute_skill_gap
from app.schemas.job import SearchRequest
from app.services.job_service import (
    execute_search,
    fetch_jobs_map,
    get_job_detail_service,
    load_candidate_context,
)


# ---------------------------------------------------------------------------
# Tool Input Schemas
# ---------------------------------------------------------------------------


class SearchJobsInput(BaseModel):
    query: str = Field(default="", max_length=300)
    mode: str = Field(default="hybrid", pattern="^(keyword|semantic|hybrid|personalized)$")
    location: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None
    max_experience: float | None = Field(default=None, ge=0, le=30)
    skills: list[str] = Field(default_factory=list)
    limit: int = Field(default=6, ge=1, le=20)


class GetJobDetailsInput(BaseModel):
    job_id: int = Field(ge=1)


class EmptyInput(BaseModel):
    pass


class RecommendJobsInput(BaseModel):
    focus_query: str = Field(default="", max_length=300)
    location: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None
    limit: int = Field(default=5, ge=1, le=15)


class CompareJobsInput(BaseModel):
    job_ids: list[int] = Field(min_length=2, max_length=5)


class AnalyzeSkillGapInput(BaseModel):
    job_id: int = Field(ge=1)


class SaveJobInput(BaseModel):
    job_id: int = Field(ge=1)


class UpdateUserPreferencesInput(BaseModel):
    preferred_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    work_modes: list[str] | None = None
    employment_types: list[str] | None = None
    preferred_company_stages: list[str] | None = None
    remote_only: bool | None = None
    memory_note: str | None = Field(default=None, max_length=400)
    user_confirmed: bool = Field(
        default=False,
        description="Must be true only when the user explicitly asked to update preferences or remember a fact.",
    )


class RetrieveUserMemoryInput(BaseModel):
    limit: int = Field(default=15, ge=1, le=50)


@dataclass
class ToolSpec:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[Session, int, BaseModel], tuple[dict[str, Any], str]]


# ---------------------------------------------------------------------------
# Tool Implementations (Allowlisted, User-Scoped, Grounded)
# ---------------------------------------------------------------------------


def _tool_search_jobs(db: Session, user_id: int, args: SearchJobsInput) -> tuple[dict[str, Any], str]:
    req = SearchRequest(
        query=args.query,
        mode=args.mode,  # type: ignore[arg-type]
        location=args.location,
        employment_type=args.employment_type,
        work_mode=args.work_mode,
        max_experience=args.max_experience,
        skills=args.skills,
        limit=args.limit,
        offset=0,
    )
    res = execute_search(db, req, user_id=user_id)
    jobs_out = [
        {
            "job_id": j.id,
            "external_id": j.external_id,
            "title": j.title,
            "company": j.company.name,
            "location": j.location,
            "work_mode": j.work_mode,
            "employment_type": j.employment_type,
            "experience_required": j.experience_required,
            "skills": j.skills,
            "matched_skills": j.matched_skills,
            "missing_skills": j.missing_skills,
            "match_score": j.match_score,
            "salary_min": j.salary_min,
            "salary_max": j.salary_max,
            "salary_currency": j.salary_currency,
            "is_demo_data": j.is_demo_data,
        }
        for j in res.items
    ]
    summary = (
        f"Searched {res.total} eligible jobs ({args.mode} mode) and retrieved "
        f"{len(jobs_out)} matches in {res.latency_ms:.1f}ms."
    )
    return {"total": res.total, "latency_ms": res.latency_ms, "jobs": jobs_out}, summary


def _tool_get_job_details(
    db: Session, user_id: int, args: GetJobDetailsInput
) -> tuple[dict[str, Any], str]:
    detail = get_job_detail_service(db, args.job_id, user_id=user_id)
    if detail is None:
        return {"found": False, "job_id": args.job_id}, f"Job #{args.job_id} was not found."
    payload = {
        "found": True,
        "job_id": detail.id,
        "external_id": detail.external_id,
        "title": detail.title,
        "company": detail.company.name,
        "company_stage": detail.company.company_stage,
        "location": detail.location,
        "work_mode": detail.work_mode,
        "employment_type": detail.employment_type,
        "experience_required": detail.experience_required,
        "skills": detail.skills,
        "matched_skills": detail.matched_skills,
        "missing_skills": detail.missing_skills,
        "match_score": detail.match_score,
        "explanation": detail.explanation,
        "responsibilities": detail.responsibilities,
        "requirements": detail.requirements,
        "description": detail.description[:1200],
        "original_url": detail.original_url,
    }
    return payload, f"Retrieved details for Job #{detail.id}: {detail.title} at {detail.company.name}."


def _tool_get_candidate_profile(
    db: Session, user_id: int, _args: EmptyInput
) -> tuple[dict[str, Any], str]:
    user = db.scalar(select(User).where(User.id == user_id))
    profile, cand_skills, pref, saved_ids, _app_map = load_candidate_context(db, user_id)
    payload = {
        "full_name": user.full_name if user else "Candidate",
        "headline": profile.headline if profile else None,
        "education": profile.education if profile else None,
        "degree_field": profile.degree_field if profile else None,
        "graduation_year": profile.graduation_year if profile else None,
        "experience_years": profile.experience_years if profile else 0.0,
        "experience_level": profile.experience_level if profile else "fresher",
        "skills": cand_skills,
        "preferences": {
            "preferred_roles": pref.preferred_roles if pref else [],
            "preferred_locations": pref.preferred_locations if pref else [],
            "work_modes": pref.work_modes if pref else [],
            "employment_types": pref.employment_types if pref else [],
            "preferred_company_stages": pref.preferred_company_stages if pref else [],
            "remote_only": pref.remote_only if pref else False,
        },
        "saved_jobs_count": len(saved_ids),
    }
    return payload, f"Retrieved candidate profile ({len(cand_skills)} skills, {payload['experience_level']} level)."


def _tool_recommend_jobs(
    db: Session, user_id: int, args: RecommendJobsInput
) -> tuple[dict[str, Any], str]:
    profile, cand_skills, pref, _saved, _apps = load_candidate_context(db, user_id)
    query_parts = [args.focus_query.strip()] if args.focus_query.strip() else []
    if not query_parts:
        if pref and pref.preferred_roles:
            query_parts.extend(pref.preferred_roles[:3])
        if profile and profile.degree_field:
            query_parts.append(profile.degree_field)
        if cand_skills:
            query_parts.extend(cand_skills[:5])
    combined_query = " ".join(query_parts).strip() or "software engineer"

    req = SearchRequest(
        query=combined_query,
        mode="personalized",
        location=args.location,
        employment_type=args.employment_type,
        work_mode=args.work_mode,
        sort_by="match",
        limit=args.limit,
        offset=0,
    )
    res = execute_search(db, req, user_id=user_id)
    recs = [
        {
            "job_id": j.id,
            "title": j.title,
            "company": j.company.name,
            "location": j.location,
            "work_mode": j.work_mode,
            "employment_type": j.employment_type,
            "experience_required": j.experience_required,
            "match_score": j.match_score,
            "matched_skills": j.matched_skills,
            "missing_skills": j.missing_skills,
            "explanation": j.explanation,
            "score_breakdown": j.score_breakdown.model_dump() if j.score_breakdown else None,
        }
        for j in res.items
    ]
    return {"query_used": combined_query, "recommendations": recs}, (
        f"Applied candidate profile & preferences; returned {len(recs)} ranked opportunities."
    )


def _tool_compare_jobs(
    db: Session, user_id: int, args: CompareJobsInput
) -> tuple[dict[str, Any], str]:
    profile, cand_skills, pref, saved_ids, app_map = load_candidate_context(db, user_id)
    jobs_map = fetch_jobs_map(db, args.job_ids)
    comparisons = []
    for jid in args.job_ids:
        job = jobs_map.get(jid)
        if not job:
            comparisons.append({"job_id": jid, "found": False})
            continue
        job_skills = [js.skill.name for js in job.job_skills if js.skill]
        matched, missing, cov = compute_skill_gap(job_skills, cand_skills)
        comparisons.append(
            {
                "job_id": job.id,
                "found": True,
                "title": job.title,
                "company": job.company.name,
                "location": job.location,
                "work_mode": job.work_mode,
                "employment_type": job.employment_type,
                "experience_required": job.experience_required,
                "salary_min": job.salary_min,
                "salary_max": job.salary_max,
                "salary_currency": job.salary_currency,
                "required_skills": job_skills,
                "matched_skills": matched,
                "missing_skills": missing,
                "skill_coverage": cov,
                "is_saved": job.id in saved_ids,
                "application_status": app_map.get(job.id),
            }
        )
    return {"comparisons": comparisons}, f"Compared candidate profile against {len(comparisons)} jobs."


def _tool_analyze_skill_gap(
    db: Session, user_id: int, args: AnalyzeSkillGapInput
) -> tuple[dict[str, Any], str]:
    profile, cand_skills, _pref, _saved, _apps = load_candidate_context(db, user_id)
    jobs_map = fetch_jobs_map(db, [args.job_id])
    job = jobs_map.get(args.job_id)
    if not job:
        return {"found": False, "job_id": args.job_id}, f"Job #{args.job_id} not found."
    job_skills = [js.skill.name for js in job.job_skills if js.skill]
    matched, missing, coverage = compute_skill_gap(job_skills, cand_skills)
    return {
        "found": True,
        "job_id": job.id,
        "title": job.title,
        "company": job.company.name,
        "candidate_skills": cand_skills,
        "required_skills": job_skills,
        "matched_skills": matched,
        "missing_skills": missing,
        "skill_coverage_pct": round(coverage * 100, 1),
        "experience_required": job.experience_required,
        "candidate_experience": profile.experience_years if profile else 0.0,
    }, f"Analyzed skill gap for Job #{job.id}: {len(matched)} matched, {len(missing)} missing."


def _tool_get_saved_jobs(
    db: Session, user_id: int, _args: EmptyInput
) -> tuple[dict[str, Any], str]:
    rows = db.scalars(
        select(SavedJob)
        .where(SavedJob.user_id == user_id)
        .order_by(SavedJob.created_at.desc())
    ).all()
    jobs_map = fetch_jobs_map(db, [r.job_id for r in rows])
    items = []
    for r in rows:
        j = jobs_map.get(r.job_id)
        if j:
            items.append(
                {
                    "job_id": j.id,
                    "title": j.title,
                    "company": j.company.name,
                    "location": j.location,
                    "employment_type": j.employment_type,
                }
            )
    return {"saved_jobs": items}, f"Retrieved {len(items)} saved jobs."


def _tool_save_job(db: Session, user_id: int, args: SaveJobInput) -> tuple[dict[str, Any], str]:
    job = db.scalar(select(Job).where(Job.id == args.job_id))
    if not job:
        return {"saved": False, "error": f"Job #{args.job_id} does not exist"}, f"Job #{args.job_id} not found."
    existing = db.scalar(
        select(SavedJob).where(SavedJob.user_id == user_id, SavedJob.job_id == args.job_id)
    )
    if not existing:
        db.add(SavedJob(user_id=user_id, job_id=args.job_id))
        db.commit()
    return {"saved": True, "job_id": job.id, "title": job.title}, f"Saved Job #{job.id} ({job.title})."


def _tool_update_user_preferences(
    db: Session, user_id: int, args: UpdateUserPreferencesInput
) -> tuple[dict[str, Any], str]:
    if not args.user_confirmed:
        return {
            "updated": False,
            "requires_confirmation": True,
            "message": "Explicit user authorization is required before modifying preferences or memory.",
        }, "Skipped preference update (explicit user confirmation required)."

    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    if pref is None:
        pref = UserPreference(user_id=user_id)
        db.add(pref)

    changed_fields: list[str] = []
    if args.preferred_roles is not None:
        pref.preferred_roles = args.preferred_roles
        changed_fields.append("preferred_roles")
    if args.preferred_locations is not None:
        pref.preferred_locations = args.preferred_locations
        changed_fields.append("preferred_locations")
    if args.work_modes is not None:
        pref.work_modes = args.work_modes
        changed_fields.append("work_modes")
    if args.employment_types is not None:
        pref.employment_types = args.employment_types
        changed_fields.append("employment_types")
    if args.preferred_company_stages is not None:
        pref.preferred_company_stages = args.preferred_company_stages
        changed_fields.append("preferred_company_stages")
    if args.remote_only is not None:
        pref.remote_only = args.remote_only
        changed_fields.append("remote_only")
    db.commit()

    if args.memory_note:
        add_user_memory(
            db,
            user_id=user_id,
            content=args.memory_note,
            category="preference",
            source_type="user_stated",
        )
        changed_fields.append("memory_note")

    return {"updated": True, "changed_fields": changed_fields}, (
        f"Updated candidate preferences ({', '.join(changed_fields) or 'no changes'})."
    )


def _tool_retrieve_user_memory(
    db: Session, user_id: int, args: RetrieveUserMemoryInput
) -> tuple[dict[str, Any], str]:
    memories = get_user_memories(db, user_id, limit=args.limit)
    items = [
        {
            "id": m.id,
            "category": m.category,
            "content": m.content,
            "source_type": m.source_type,
            "confidence": m.confidence,
        }
        for m in memories
    ]
    return {"memories": items}, f"Retrieved {len(items)} persistent user memory items."


TOOL_REGISTRY: dict[str, ToolSpec] = {
    "search_jobs": ToolSpec(
        name="search_jobs",
        description="Search active jobs using keyword, semantic, hybrid (RRF), or personalized retrieval with optional filters.",
        input_model=SearchJobsInput,
        handler=_tool_search_jobs,
    ),
    "get_job_details": ToolSpec(
        name="get_job_details",
        description="Retrieve full description, responsibilities, requirements, and skill gap for a specific job ID.",
        input_model=GetJobDetailsInput,
        handler=_tool_get_job_details,
    ),
    "get_candidate_profile": ToolSpec(
        name="get_candidate_profile",
        description="Retrieve the authenticated candidate's profile, education, skills, and structured preferences.",
        input_model=EmptyInput,
        handler=_tool_get_candidate_profile,
    ),
    "recommend_jobs": ToolSpec(
        name="recommend_jobs",
        description="Return top personalized job recommendations scored by retrieval relevance, skill coverage, experience fit, preferences, and freshness.",
        input_model=RecommendJobsInput,
        handler=_tool_recommend_jobs,
    ),
    "compare_jobs": ToolSpec(
        name="compare_jobs",
        description="Compare 2 to 5 job IDs side by side against the candidate's skills and profile.",
        input_model=CompareJobsInput,
        handler=_tool_compare_jobs,
    ),
    "analyze_skill_gap": ToolSpec(
        name="analyze_skill_gap",
        description="Analyze matched and missing skills for a specific job ID relative to the candidate's profile.",
        input_model=AnalyzeSkillGapInput,
        handler=_tool_analyze_skill_gap,
    ),
    "get_saved_jobs": ToolSpec(
        name="get_saved_jobs",
        description="List jobs bookmarked by the candidate.",
        input_model=EmptyInput,
        handler=_tool_get_saved_jobs,
    ),
    "save_job": ToolSpec(
        name="save_job",
        description="Bookmark a specific job ID for the candidate.",
        input_model=SaveJobInput,
        handler=_tool_save_job,
    ),
    "update_user_preferences": ToolSpec(
        name="update_user_preferences",
        description="Update candidate job preferences or persist a stated preference memory. Requires user_confirmed=true when explicitly authorized by the user.",
        input_model=UpdateUserPreferencesInput,
        handler=_tool_update_user_preferences,
    ),
    "retrieve_user_memory": ToolSpec(
        name="retrieve_user_memory",
        description="Retrieve persistent user-stated and inferred memories for the current candidate.",
        input_model=RetrieveUserMemoryInput,
        handler=_tool_retrieve_user_memory,
    ),
}


def execute_allowlisted_tool(
    db: Session,
    *,
    user_id: int,
    conversation_id: int | None,
    tool_name: str,
    raw_arguments: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate arguments, run allowlisted tool, and persist ToolExecutionLog."""
    t0 = time.perf_counter()
    spec = TOOL_REGISTRY.get(tool_name)
    if spec is None:
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        trace = {
            "tool_name": tool_name,
            "arguments": raw_arguments,
            "summary": f"Blocked unknown tool '{tool_name}'.",
            "status": "rejected",
            "latency_ms": latency_ms,
        }
        return {"error": f"Tool '{tool_name}' is not allowlisted."}, trace

    try:
        validated = spec.input_model.model_validate(raw_arguments or {})
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        summary = f"Argument validation failed for {tool_name}: {exc}"
        db.add(
            ToolExecutionLog(
                conversation_id=conversation_id,
                user_id=user_id,
                tool_name=tool_name,
                arguments_json=raw_arguments or {},
                summary=summary[:500],
                status="validation_error",
                latency_ms=latency_ms,
            )
        )
        db.commit()
        return {"error": summary}, {
            "tool_name": tool_name,
            "arguments": raw_arguments or {},
            "summary": summary,
            "status": "validation_error",
            "latency_ms": latency_ms,
        }

    try:
        result, summary = spec.handler(db, user_id, validated)
        status = "success"
    except Exception as exc:
        result = {"error": str(exc)}
        summary = f"Tool {tool_name} failed: {exc}"
        status = "error"

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    safe_args = validated.model_dump()
    db.add(
        ToolExecutionLog(
            conversation_id=conversation_id,
            user_id=user_id,
            tool_name=tool_name,
            arguments_json=safe_args,
            summary=summary[:500],
            status=status,
            latency_ms=latency_ms,
        )
    )
    db.commit()

    trace = {
        "tool_name": tool_name,
        "arguments": safe_args,
        "summary": summary,
        "status": status,
        "latency_ms": latency_ms,
    }
    return result, trace
