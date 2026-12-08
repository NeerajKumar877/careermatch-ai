from __future__ import annotations

from datetime import datetime, timezone

from app.core.config import get_settings
from app.models.job import Job
from app.models.user import CandidateProfile, UserPreference
from app.retrieval.hybrid import RetrievalCandidate
from app.schemas.job import ScoreBreakdown


def normalize_skill_set(skills: list[str]) -> set[str]:
    return {s.strip().lower() for s in skills if s and s.strip()}


def compute_skill_gap(
    job_skills: list[str],
    candidate_skills: list[str],
) -> tuple[list[str], list[str], float]:
    """Return (matched_skills, missing_skills, coverage_ratio) using set difference."""
    cand_norm = normalize_skill_set(candidate_skills)
    matched: list[str] = []
    missing: list[str] = []
    seen: set[str] = set()

    for skill in job_skills:
        norm = skill.strip().lower()
        if not norm or norm in seen:
            continue
        seen.add(norm)
        if norm in cand_norm:
            matched.append(skill)
        else:
            missing.append(skill)

    total = len(matched) + len(missing)
    coverage = (len(matched) / total) if total > 0 else 0.5
    return matched, missing, round(coverage, 4)


def compute_experience_compatibility(
    experience_required: float,
    candidate_experience: float | None,
) -> float:
    """Compute experience fit in [0, 1] without penalizing over-qualification severely."""
    if candidate_experience is None:
        return 0.5
    if experience_required <= 0:
        return 1.0 if candidate_experience <= 2.0 else 0.85
    if candidate_experience >= experience_required:
        gap = candidate_experience - experience_required
        return round(max(0.75, 1.0 - 0.05 * gap), 4)
    deficit = experience_required - candidate_experience
    if deficit <= 1.0:
        return 0.65
    if deficit <= 2.0:
        return 0.35
    return 0.1


def compute_preference_alignment(
    job: Job,
    preference: UserPreference | None,
) -> tuple[float, list[str]]:
    """Compute soft candidate preference alignment in [0, 1] with reasons."""
    if preference is None:
        return 0.5, []

    checks: list[float] = []
    reasons: list[str] = []

    if preference.preferred_locations:
        loc_lower = job.location.lower()
        pref_locs = [l.lower() for l in preference.preferred_locations]
        if any(pl in loc_lower for pl in pref_locs) or (
            preference.remote_only and job.work_mode.lower() == "remote"
        ):
            checks.append(1.0)
            reasons.append(f"location matches {job.location}")
        elif job.work_mode.lower() == "remote":
            checks.append(0.75)
            reasons.append("remote-friendly")
        else:
            checks.append(0.15)

    if preference.work_modes:
        if job.work_mode.lower() in [m.lower() for m in preference.work_modes]:
            checks.append(1.0)
            reasons.append(f"{job.work_mode} work mode")
        else:
            checks.append(0.2)
    elif preference.remote_only:
        checks.append(1.0 if job.work_mode.lower() == "remote" else 0.0)

    if preference.employment_types:
        if job.employment_type.lower() in [t.lower() for t in preference.employment_types]:
            checks.append(1.0)
            reasons.append(f"{job.employment_type} role")
        else:
            checks.append(0.2)

    if preference.preferred_roles:
        title_lower = job.title.lower()
        if any(role.lower() in title_lower for role in preference.preferred_roles):
            checks.append(1.0)
            reasons.append("matches target role")
        else:
            checks.append(0.35)

    if preference.preferred_company_stages and job.company and job.company.company_stage:
        if job.company.company_stage.lower() in [
            s.lower() for s in preference.preferred_company_stages
        ]:
            checks.append(1.0)
            reasons.append(f"{job.company.company_stage} company stage")
        else:
            checks.append(0.3)

    if preference.min_salary is not None:
        # Missing salary is explicitly neutral (0.5), never treated as 0
        if job.salary_max is None and job.salary_min is None:
            checks.append(0.5)
        elif (job.salary_max or job.salary_min or 0) >= preference.min_salary:
            checks.append(1.0)
            reasons.append("meets salary expectation")
        else:
            checks.append(0.15)

    if not checks:
        return 0.6, reasons
    return round(sum(checks) / len(checks), 4), reasons


def compute_freshness_score(posted_at: datetime, now: datetime | None = None) -> float:
    ref = now or datetime.now(timezone.utc)
    posted = posted_at if posted_at.tzinfo else posted_at.replace(tzinfo=timezone.utc)
    age_days = max(0.0, (ref - posted).total_seconds() / 86400.0)
    if age_days <= 3:
        return 1.0
    if age_days >= 60:
        return 0.2
    return round(max(0.2, 1.0 - (age_days / 75.0)), 4)


def score_and_explain_job(
    *,
    job: Job,
    candidate_skills: list[str],
    profile: CandidateProfile | None,
    preference: UserPreference | None,
    retrieval_candidate: RetrievalCandidate | None,
    now: datetime | None = None,
) -> tuple[ScoreBreakdown, list[str], list[str], str]:
    """Compute transparent 5-factor match score breakdown and evidence-backed explanation."""
    settings = get_settings()
    job_skills = [js.skill.name for js in job.job_skills if js.skill]
    matched, missing, skill_cov = compute_skill_gap(job_skills, candidate_skills)

    cand_exp = profile.experience_years if profile else None
    exp_compat = compute_experience_compatibility(job.experience_required, cand_exp)
    pref_align, pref_reasons = compute_preference_alignment(job, preference)
    freshness = compute_freshness_score(job.posted_at, now=now)

    ret_score = retrieval_candidate.retrieval_score if retrieval_candidate else 0.5

    final = (
        settings.ranking_weight_retrieval * ret_score
        + settings.ranking_weight_skills * skill_cov
        + settings.ranking_weight_experience * exp_compat
        + settings.ranking_weight_preferences * pref_align
        + settings.ranking_weight_freshness * freshness
    )
    final_rounded = round(min(1.0, max(0.0, final)) * 100, 1)

    breakdown = ScoreBreakdown(
        retrieval_score=round(ret_score, 4),
        skill_coverage=round(skill_cov, 4),
        experience_compatibility=round(exp_compat, 4),
        preference_alignment=round(pref_align, 4),
        freshness_score=round(freshness, 4),
        final_score=final_rounded,
        bm25_score=retrieval_candidate.bm25_score if retrieval_candidate else None,
        semantic_similarity=retrieval_candidate.semantic_similarity if retrieval_candidate else None,
        rrf_score=retrieval_candidate.rrf_score if retrieval_candidate else None,
        cross_encoder_score=retrieval_candidate.cross_encoder_score if retrieval_candidate else None,
    )

    parts: list[str] = []
    if matched:
        parts.append(f"Matches {len(matched)}/{len(job_skills)} listed skills ({', '.join(matched[:4])})")
    elif job_skills:
        parts.append(f"Requires {', '.join(job_skills[:3])} (currently missing from your profile)")

    if missing:
        parts.append(f"Missing: {', '.join(missing[:3])}")

    if exp_compat >= 0.8:
        parts.append(f"Fits {job.experience_required:g}+ yrs experience requirement")
    elif exp_compat < 0.5:
        parts.append(f"Requires {job.experience_required:g}+ yrs experience")

    if pref_reasons:
        parts.append("Preference alignment: " + ", ".join(pref_reasons[:2]))

    if job.salary_min is None and job.salary_max is None:
        parts.append("Compensation not disclosed")

    explanation = ". ".join(parts) + "." if parts else "Ranked by retrieval relevance and profile alignment."
    return breakdown, matched, missing, explanation
