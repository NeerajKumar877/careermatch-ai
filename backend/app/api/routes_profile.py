from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.ingestion.pipeline import standardize_skill
from app.models.job import CandidateSkill, Skill
from app.models.user import CandidateProfile, User, UserPreference
from app.schemas.profile import (
    PreferencesRead,
    PreferencesUpdate,
    ProfileRead,
    ProfileUpdate,
    ProjectItem,
    ResumeExtractionPreview,
    WorkExperienceItem,
)
from app.services.resume_parser import extract_resume_preview

router = APIRouter(prefix="/api/v1", tags=["profile"])


def _build_profile_read(db: Session, user: User) -> ProfileRead:
    profile = db.scalar(
        select(CandidateProfile)
        .where(CandidateProfile.user_id == user.id)
        .options(selectinload(CandidateProfile.candidate_skills).selectinload(CandidateSkill.skill))
    )
    if profile is None:
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)

    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
    skills = [cs.skill.name for cs in profile.candidate_skills if cs.skill]
    return ProfileRead(
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        headline=profile.headline,
        education=profile.education,
        degree_field=profile.degree_field,
        graduation_year=profile.graduation_year,
        experience_years=profile.experience_years,
        experience_level=profile.experience_level,
        bio=profile.bio,
        skills=skills,
        preferred_roles=pref.preferred_roles if pref else [],
        preferred_locations=pref.preferred_locations if pref else [],
        projects=[ProjectItem.model_validate(p) for p in (profile.projects or [])],
        work_experience=[WorkExperienceItem.model_validate(w) for w in (profile.work_experience or [])],
        resume_filename=profile.resume_filename,
        resume_extracted_at=profile.resume_extracted_at,
    )


@router.get("/profile", response_model=ProfileRead)
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _build_profile_read(db, current_user)


@router.put("/profile", response_model=ProfileRead)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()

    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == current_user.id))
    if profile is None:
        profile = CandidateProfile(user_id=current_user.id)
        db.add(profile)
        db.flush()

    if payload.headline is not None:
        profile.headline = payload.headline
    if payload.education is not None:
        profile.education = payload.education
    if payload.degree_field is not None:
        profile.degree_field = payload.degree_field
    if payload.graduation_year is not None:
        profile.graduation_year = payload.graduation_year
    if payload.experience_years is not None:
        profile.experience_years = payload.experience_years
    if payload.experience_level is not None:
        profile.experience_level = payload.experience_level
    if payload.bio is not None:
        profile.bio = payload.bio
    if payload.projects is not None:
        profile.projects = [p.model_dump() for p in payload.projects]
    if payload.work_experience is not None:
        profile.work_experience = [w.model_dump() for w in payload.work_experience]

    if payload.skills is not None:
        db.query(CandidateSkill).filter(CandidateSkill.candidate_id == profile.id).delete()
        seen: set[str] = set()
        for raw_skill in payload.skills:
            std = standardize_skill(raw_skill)
            norm = std.lower()
            if not norm or norm in seen:
                continue
            seen.add(norm)
            sk = db.scalar(select(Skill).where(Skill.normalized_name == norm))
            if sk is None:
                sk = Skill(name=std, normalized_name=norm)
                db.add(sk)
                db.flush()
            db.add(CandidateSkill(candidate_id=profile.id, skill_id=sk.id))

    if payload.preferred_roles is not None or payload.preferred_locations is not None:
        pref = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
        if pref is None:
            pref = UserPreference(user_id=current_user.id)
            db.add(pref)
        if payload.preferred_roles is not None:
            pref.preferred_roles = payload.preferred_roles
        if payload.preferred_locations is not None:
            pref.preferred_locations = payload.preferred_locations

    db.commit()
    return _build_profile_read(db, current_user)


@router.post("/profile/resume-preview", response_model=ResumeExtractionPreview)
async def preview_resume_extraction(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported for resume extraction.",
        )
    content = await file.read()
    try:
        preview = extract_resume_preview(file.filename or "resume.pdf", content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == current_user.id))
    if profile:
        profile.resume_filename = preview.filename
        profile.resume_extracted_at = datetime.now(timezone.utc)
        db.commit()
    return preview


@router.get("/preferences", response_model=PreferencesRead)
def get_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    if pref is None:
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return PreferencesRead(
        preferred_roles=pref.preferred_roles,
        preferred_locations=pref.preferred_locations,
        work_modes=pref.work_modes,
        employment_types=pref.employment_types,
        preferred_company_stages=pref.preferred_company_stages,
        min_salary=pref.min_salary,
        salary_currency=pref.salary_currency,
        remote_only=pref.remote_only,
    )


@router.put("/preferences", response_model=PreferencesRead)
def update_preferences(
    payload: PreferencesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pref = db.scalar(select(UserPreference).where(UserPreference.user_id == current_user.id))
    if pref is None:
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)

    for field in (
        "preferred_roles",
        "preferred_locations",
        "work_modes",
        "employment_types",
        "preferred_company_stages",
        "min_salary",
        "salary_currency",
        "remote_only",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(pref, field, val)
    db.commit()
    db.refresh(pref)
    return PreferencesRead(
        preferred_roles=pref.preferred_roles,
        preferred_locations=pref.preferred_locations,
        work_modes=pref.work_modes,
        employment_types=pref.employment_types,
        preferred_company_stages=pref.preferred_company_stages,
        min_salary=pref.min_salary,
        salary_currency=pref.salary_currency,
        remote_only=pref.remote_only,
    )
