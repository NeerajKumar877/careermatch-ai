from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ProjectItem(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=1000)
    technologies: list[str] = Field(default_factory=list)
    url: str | None = None


class WorkExperienceItem(BaseModel):
    company: str = Field(min_length=1, max_length=160)
    role: str = Field(min_length=1, max_length=160)
    duration: str = Field(default="", max_length=100)
    highlights: str = Field(default="", max_length=1000)


class ProfileRead(BaseModel):
    user_id: int
    full_name: str
    email: str
    headline: str | None = None
    education: str | None = None
    degree_field: str | None = None
    graduation_year: int | None = None
    experience_years: float = 0.0
    experience_level: str = "fresher"
    bio: str | None = None
    skills: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    work_experience: list[WorkExperienceItem] = Field(default_factory=list)
    resume_filename: str | None = None
    resume_extracted_at: datetime | None = None


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    headline: str | None = Field(default=None, max_length=240)
    education: str | None = Field(default=None, max_length=240)
    degree_field: str | None = Field(default=None, max_length=120)
    graduation_year: int | None = Field(default=None, ge=1980, le=2035)
    experience_years: float | None = Field(default=None, ge=0.0, le=50.0)
    experience_level: str | None = Field(default=None, max_length=40)
    bio: str | None = Field(default=None, max_length=4000)
    skills: list[str] | None = None
    preferred_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    projects: list[ProjectItem] | None = None
    work_experience: list[WorkExperienceItem] | None = None


class PreferencesRead(BaseModel):
    preferred_roles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    work_modes: list[str] = Field(default_factory=list)
    employment_types: list[str] = Field(default_factory=list)
    preferred_company_stages: list[str] = Field(default_factory=list)
    min_salary: int | None = None
    salary_currency: str = "INR"
    remote_only: bool = False


class PreferencesUpdate(BaseModel):
    preferred_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    work_modes: list[str] | None = None
    employment_types: list[str] | None = None
    preferred_company_stages: list[str] | None = None
    min_salary: int | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default=None, max_length=16)
    remote_only: bool | None = None


class ResumeExtractionPreview(BaseModel):
    filename: str
    raw_text_preview: str
    extracted_education: str | None = None
    extracted_degree_field: str | None = None
    extracted_graduation_year: int | None = None
    extracted_skills: list[str] = Field(default_factory=list)
    extracted_projects: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
