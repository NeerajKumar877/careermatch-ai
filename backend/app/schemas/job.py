from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class CompanyRead(BaseModel):
    id: int
    name: str
    website: str | None = None
    industry: str | None = None
    company_stage: str | None = None
    headquarters: str | None = None
    description: str | None = None

    model_config = {"from_attributes": True}


class ScoreBreakdown(BaseModel):
    retrieval_score: float = 0.0
    skill_coverage: float = 0.0
    experience_compatibility: float = 0.0
    preference_alignment: float = 0.0
    freshness_score: float = 0.0
    final_score: float = 0.0
    bm25_score: float | None = None
    semantic_similarity: float | None = None
    rrf_score: float | None = None
    cross_encoder_score: float | None = None


class JobSummary(BaseModel):
    id: int
    source: str
    external_id: str
    title: str
    company: CompanyRead
    location: str
    employment_type: str
    work_mode: str
    experience_required: float
    experience_level: str
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    original_url: str | None = None
    is_demo_data: bool
    posted_at: datetime
    skills: list[str] = Field(default_factory=list)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    match_score: float | None = None
    score_breakdown: ScoreBreakdown | None = None
    explanation: str | None = None
    is_saved: bool = False
    application_status: str | None = None


class JobDetail(JobSummary):
    description: str
    responsibilities: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    similar_jobs: list[JobSummary] = Field(default_factory=list)


class JobListResponse(BaseModel):
    items: list[JobSummary]
    total: int
    limit: int
    offset: int
    next_cursor: int | None = None
    latency_ms: float


class SearchRequest(BaseModel):
    query: str = Field(default="", max_length=500)
    mode: Literal["keyword", "semantic", "hybrid", "personalized"] = "hybrid"
    location: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None
    max_experience: float | None = Field(default=None, ge=0, le=30)
    min_salary: int | None = Field(default=None, ge=0)
    skills: list[str] = Field(default_factory=list)
    sort_by: Literal["relevance", "recent", "salary_desc", "match"] = "relevance"
    use_cross_encoder: bool = False
    limit: int = Field(default=20, ge=1, le=50)
    offset: int = Field(default=0, ge=0)


class SearchDebugStage(BaseModel):
    stage: str
    candidate_count: int
    latency_ms: float
    notes: str


class SearchResponse(BaseModel):
    query: str
    mode: str
    items: list[JobSummary]
    total: int
    latency_ms: float
    pipeline_stages: list[SearchDebugStage] = Field(default_factory=list)
    retrieval_explanation: str = ""


class SavedJobCreate(BaseModel):
    job_id: int


class SavedJobRead(BaseModel):
    id: int
    job_id: int
    created_at: datetime
    job: JobSummary


class ApplicationCreate(BaseModel):
    job_id: int
    status: Literal["saved", "applied", "interviewing", "offer", "rejected"] = "saved"
    notes: str | None = Field(default=None, max_length=4000)


class ApplicationUpdate(BaseModel):
    status: Literal["saved", "applied", "interviewing", "offer", "rejected"] | None = None
    notes: str | None = Field(default=None, max_length=4000)


class ApplicationRead(BaseModel):
    id: int
    job_id: int
    status: str
    notes: str | None = None
    applied_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    job: JobSummary
