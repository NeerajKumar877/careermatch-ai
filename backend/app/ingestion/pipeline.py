from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import hash_password
from app.models.agent import UserMemory
from app.models.job import CandidateSkill, Company, Job, JobSkill, Skill
from app.models.ops import IngestionRun
from app.models.user import CandidateProfile, User, UserPreference
from app.retrieval.bm25 import bm25_index
from app.retrieval.embeddings import build_job_embedding_text, embedding_service

logger = get_logger(__name__)

SKILL_ALIASES = {
    "js": "JavaScript",
    "ts": "TypeScript",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "py": "Python",
    "cpp": "C++",
    "c++": "C++",
    "node": "Node.js",
    "nodejs": "Node.js",
    "react.js": "React",
    "reactjs": "React",
    "fastapi": "FastAPI",
    "pytorch": "PyTorch",
    "llm": "LLMs",
    "llms": "LLMs",
    "nlp": "NLP",
    "rag": "RAG",
    "k8s": "Kubernetes",
    "cicd": "CI/CD",
    "ci/cd": "CI/CD",
    "tailwind": "Tailwind CSS",
    "tailwind css": "Tailwind CSS",
}

EMPLOYMENT_TYPE_MAP = {
    "full_time": "full-time",
    "fulltime": "full-time",
    "full-time": "full-time",
    "intern": "internship",
    "internship": "internship",
    "part-time": "part-time",
    "contract": "contract",
}


class RawCompanyInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    website: str | None = None
    industry: str | None = None
    company_stage: str | None = None
    headquarters: str | None = None
    description: str | None = None


class RawJobInput(BaseModel):
    source: str = Field(min_length=1, max_length=64)
    external_id: str = Field(min_length=1, max_length=160)
    is_demo_data: bool = True
    title: str = Field(min_length=2, max_length=240)
    company: RawCompanyInput
    description: str = Field(min_length=10)
    responsibilities: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    location: str = Field(default="Remote", max_length=160)
    employment_type: str = Field(default="full-time", max_length=48)
    work_mode: str = Field(default="hybrid", max_length=32)
    experience_required: float = Field(default=0.0, ge=0.0, le=30.0)
    experience_level: str = Field(default="fresher", max_length=40)
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    original_url: str | None = None
    skills: list[str] = Field(default_factory=list)
    posted_at: datetime | None = None


def standardize_skill(raw: str) -> str:
    cleaned = " ".join(raw.strip().split())
    alias = SKILL_ALIASES.get(cleaned.lower())
    return alias if alias else cleaned


def standardize_employment_type(raw: str) -> str:
    cleaned = raw.strip().lower().replace("_", "-")
    return EMPLOYMENT_TYPE_MAP.get(cleaned, cleaned or "full-time")


def standardize_work_mode(raw: str, location: str) -> str:
    cleaned = raw.strip().lower()
    if cleaned in ("remote", "hybrid", "on-site", "onsite"):
        return "on-site" if cleaned == "onsite" else cleaned
    if "remote" in location.lower():
        return "remote"
    return "hybrid"


def compute_job_content_hash(item: RawJobInput, norm_skills: list[str]) -> str:
    payload = {
        "title": item.title.strip(),
        "company": item.company.name.strip(),
        "description": item.description.strip(),
        "responsibilities": item.responsibilities,
        "requirements": item.requirements,
        "location": item.location.strip(),
        "employment_type": standardize_employment_type(item.employment_type),
        "work_mode": standardize_work_mode(item.work_mode, item.location),
        "experience_required": item.experience_required,
        "skills": sorted(s.lower() for s in norm_skills),
        "salary_min": item.salary_min,
        "salary_max": item.salary_max,
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _get_or_create_company(db: Session, comp: RawCompanyInput, cache: dict[str, Company]) -> Company:
    key = comp.name.strip().lower()
    if key in cache:
        return cache[key]
    existing = db.scalar(select(Company).where(Company.name == comp.name.strip()))
    if existing:
        cache[key] = existing
        return existing
    created = Company(
        name=comp.name.strip(),
        website=comp.website,
        industry=comp.industry,
        company_stage=comp.company_stage,
        headquarters=comp.headquarters,
        description=comp.description,
    )
    db.add(created)
    db.flush()
    cache[key] = created
    return created


def _get_or_create_skill(db: Session, name: str, cache: dict[str, Skill]) -> Skill:
    std_name = standardize_skill(name)
    norm = std_name.lower()
    if norm in cache:
        return cache[norm]
    existing = db.scalar(select(Skill).where(Skill.normalized_name == norm))
    if existing:
        cache[norm] = existing
        return existing
    created = Skill(name=std_name, normalized_name=norm)
    db.add(created)
    db.flush()
    cache[norm] = created
    return created


def fetch_greenhouse_jobs(board_token: str) -> list[dict[str, Any]]:
    """Fetch public job postings from a permitted Greenhouse board endpoint."""
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(url)
        resp.raise_for_status()
        data = resp.json()
    records: list[dict[str, Any]] = []
    for item in data.get("jobs", [])[:50]:
        loc = (item.get("location") or {}).get("name") or "Remote"
        records.append(
            {
                "source": f"greenhouse:{board_token}",
                "external_id": str(item["id"]),
                "is_demo_data": False,
                "title": item.get("title", "Software Engineer"),
                "company": {"name": board_token.replace("-", " ").title()},
                "description": (item.get("content") or item.get("title") or "")[:4000],
                "location": loc,
                "employment_type": "internship" if "intern" in item.get("title", "").lower() else "full-time",
                "work_mode": "remote" if "remote" in loc.lower() else "hybrid",
                "original_url": item.get("absolute_url"),
                "skills": [],
                "posted_at": item.get("updated_at") or datetime.now(timezone.utc).isoformat(),
            }
        )
    return records


def fetch_lever_jobs(company_slug: str) -> list[dict[str, Any]]:
    """Fetch public job postings from a permitted Lever postings endpoint."""
    url = f"https://api.lever.co/v0/postings/{company_slug}?mode=json"
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(url)
        resp.raise_for_status()
        data = resp.json()
    records: list[dict[str, Any]] = []
    for item in (data if isinstance(data, list) else [])[:50]:
        cats = item.get("categories") or {}
        loc = cats.get("location") or "Remote"
        records.append(
            {
                "source": f"lever:{company_slug}",
                "external_id": str(item["id"]),
                "is_demo_data": False,
                "title": item.get("text", "Software Engineer"),
                "company": {"name": company_slug.replace("-", " ").title()},
                "description": (item.get("descriptionPlain") or item.get("text") or "")[:4000],
                "location": loc,
                "employment_type": standardize_employment_type(cats.get("commitment") or "full-time"),
                "work_mode": "remote" if "remote" in loc.lower() else "hybrid",
                "original_url": item.get("hostedUrl"),
                "skills": [],
                "posted_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    return records


def ingest_job_records(
    db: Session,
    raw_records: list[dict[str, Any]],
    source_label: str = "demo_seed",
) -> IngestionRun:
    """Validate, deduplicate, hash, embed changed docs, and upsert jobs idempotently."""
    settings = get_settings()
    run = IngestionRun(
        source=source_label,
        status="running",
        records_fetched=len(raw_records),
        embedding_model=settings.embedding_model_name,
    )
    db.add(run)
    db.flush()

    try:
        # Deduplicate within the incoming batch by (source, external_id)
        deduped: dict[tuple[str, str], RawJobInput] = {}
        for raw in raw_records:
            validated = RawJobInput.model_validate(raw)
            deduped[(validated.source, validated.external_id)] = validated

        company_cache: dict[str, Company] = {}
        skill_cache: dict[str, Skill] = {}
        now = datetime.now(timezone.utc)

        # Identify which records are new or materially changed so unchanged embeddings are skipped
        to_embed_indices: list[int] = []
        to_embed_texts: list[str] = []
        prepared: list[tuple[RawJobInput, list[str], str, Job | None]] = []

        for item in deduped.values():
            norm_skills = []
            seen_s: set[str] = set()
            for s in item.skills:
                std = standardize_skill(s)
                if std and std.lower() not in seen_s:
                    seen_s.add(std.lower())
                    norm_skills.append(std)

            content_hash = compute_job_content_hash(item, norm_skills)
            existing = db.scalar(
                select(Job).where(
                    Job.source == item.source,
                    Job.external_id == item.external_id,
                )
            )

            needs_embedding = (
                existing is None
                or existing.content_hash != content_hash
                or existing.embedding is None
                or existing.embedding_model != settings.embedding_model_name
            )
            if needs_embedding:
                to_embed_indices.append(len(prepared))
                to_embed_texts.append(
                    build_job_embedding_text(
                        title=item.title,
                        company_name=item.company.name,
                        description=item.description,
                        responsibilities=item.responsibilities,
                        requirements=item.requirements,
                        skills=norm_skills,
                        location=item.location,
                        work_mode=standardize_work_mode(item.work_mode, item.location),
                        employment_type=standardize_employment_type(item.employment_type),
                    )
                )
            prepared.append((item, norm_skills, content_hash, existing))

        computed_vectors = embedding_service.embed_texts(to_embed_texts) if to_embed_texts else []
        vector_by_idx = {idx: vec for idx, vec in zip(to_embed_indices, computed_vectors)}

        inserted = 0
        updated = 0
        skipped = 0

        for idx, (item, norm_skills, content_hash, existing) in enumerate(prepared):
            company = _get_or_create_company(db, item.company, company_cache)
            emp_type = standardize_employment_type(item.employment_type)
            work_mode = standardize_work_mode(item.work_mode, item.location)
            posted_at = item.posted_at or now

            if existing is None:
                job = Job(
                    source=item.source,
                    external_id=item.external_id,
                    company_id=company.id,
                    title=item.title.strip(),
                    description=item.description.strip(),
                    responsibilities=item.responsibilities,
                    requirements=item.requirements,
                    location=item.location.strip(),
                    employment_type=emp_type,
                    work_mode=work_mode,
                    experience_required=item.experience_required,
                    experience_level=item.experience_level,
                    salary_min=item.salary_min,
                    salary_max=item.salary_max,
                    salary_currency=item.salary_currency,
                    original_url=item.original_url,
                    is_demo_data=item.is_demo_data,
                    embedding=vector_by_idx[idx],
                    embedding_model=settings.embedding_model_name,
                    content_hash=content_hash,
                    is_active=True,
                    posted_at=posted_at,
                    last_seen_at=now,
                )
                db.add(job)
                db.flush()
                for sname in norm_skills:
                    sk = _get_or_create_skill(db, sname, skill_cache)
                    db.add(JobSkill(job_id=job.id, skill_id=sk.id, is_required=True))
                inserted += 1
            elif existing.content_hash != content_hash or idx in vector_by_idx:
                existing.company_id = company.id
                existing.title = item.title.strip()
                existing.description = item.description.strip()
                existing.responsibilities = item.responsibilities
                existing.requirements = item.requirements
                existing.location = item.location.strip()
                existing.employment_type = emp_type
                existing.work_mode = work_mode
                existing.experience_required = item.experience_required
                existing.experience_level = item.experience_level
                existing.salary_min = item.salary_min
                existing.salary_max = item.salary_max
                existing.salary_currency = item.salary_currency
                existing.original_url = item.original_url
                existing.is_demo_data = item.is_demo_data
                if idx in vector_by_idx:
                    existing.embedding = vector_by_idx[idx]
                    existing.embedding_model = settings.embedding_model_name
                existing.content_hash = content_hash
                existing.is_active = True
                existing.posted_at = posted_at
                existing.last_seen_at = now
                db.flush()

                # Sync skills
                db.query(JobSkill).filter(JobSkill.job_id == existing.id).delete()
                for sname in norm_skills:
                    sk = _get_or_create_skill(db, sname, skill_cache)
                    db.add(JobSkill(job_id=existing.id, skill_id=sk.id, is_required=True))
                updated += 1
            else:
                existing.last_seen_at = now
                skipped += 1

        run.records_inserted = inserted
        run.records_updated = updated
        run.records_skipped = skipped
        run.embeddings_computed = len(computed_vectors)
        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        db.commit()

        if inserted > 0 or updated > 0 or bm25_index.corpus_size == 0:
            bm25_index.rebuild(db)

        logger.info(
            "ingestion_completed",
            source=source_label,
            inserted=inserted,
            updated=updated,
            skipped=skipped,
            embeddings_computed=len(computed_vectors),
        )
        return run
    except Exception as exc:
        db.rollback()
        run.status = "failed"
        run.error_message = str(exc)[:1000]
        run.completed_at = datetime.now(timezone.utc)
        db.add(run)
        db.commit()
        raise


def ingest_seed_dataset(db: Session, seed_path: Path | None = None) -> IngestionRun:
    path = seed_path or (get_settings().data_dir / "seed" / "jobs_seed.json")
    raw_records = json.loads(path.read_text(encoding="utf-8"))
    return ingest_job_records(db, raw_records, source_label="demo_seed")


def seed_demo_user(db: Session) -> User:
    """Create or retrieve the local demo candidate account with initial profile & memories."""
    demo_email = "demo@careermatch.ai"
    user = db.scalar(select(User).where(User.email == demo_email))
    if user is None:
        user = User(
            email=demo_email,
            password_hash=hash_password("DemoPass123!"),
            full_name="Aarav Sharma",
            role="admin",
            is_demo=True,
            is_active=True,
        )
        db.add(user)
        db.flush()

        profile = CandidateProfile(
            user_id=user.id,
            headline="Final-year B.Tech ECE student building backend & applied AI systems",
            education="B.Tech in Electronics and Communication Engineering (ECE)",
            degree_field="ECE",
            graduation_year=2027,
            experience_years=0.5,
            experience_level="fresher",
            bio="Interested in Python backend systems, PostgreSQL, C++, and grounded LLM search engineering.",
            projects=[
                {
                    "name": "Semantic Code & Job Search Engine",
                    "description": "Hybrid BM25 + vector search prototype with FastAPI and PostgreSQL.",
                    "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker"],
                    "url": "https://github.com/demo/semantic-search",
                },
                {
                    "name": "Embedded Telemetry Logger",
                    "description": "Low-latency C++ sensor ingestion pipeline on Linux.",
                    "technologies": ["C++", "Linux", "Python"],
                    "url": None,
                },
            ],
            work_experience=[
                {
                    "company": "Campus Systems Lab",
                    "role": "Software Engineering Intern",
                    "duration": "May 2026 - Jul 2026",
                    "highlights": "Built REST APIs in Python and automated SQL reporting pipelines.",
                }
            ],
        )
        db.add(profile)
        db.flush()

        skill_cache: dict[str, Skill] = {}
        for sname in ["Python", "SQL", "PostgreSQL", "FastAPI", "C++", "Git", "Docker", "Linux"]:
            sk = _get_or_create_skill(db, sname, skill_cache)
            db.add(CandidateSkill(candidate_id=profile.id, skill_id=sk.id, proficiency="intermediate"))

        pref = UserPreference(
            user_id=user.id,
            preferred_roles=["Backend", "AI", "Software Engineer"],
            preferred_locations=["Bangalore", "Delhi", "Remote"],
            work_modes=["remote", "hybrid"],
            employment_types=["internship", "full-time"],
            preferred_company_stages=["seed", "series-a", "series-b"],
            min_salary=None,
            salary_currency="INR",
            remote_only=False,
        )
        db.add(pref)

        memories = [
            ("education", "Graduating in 2027 with B.Tech in ECE.", "user_stated", 1.0),
            ("preference", "Prefers backend engineering, AI engineering, and startups.", "user_stated", 1.0),
            ("location", "Open to Bangalore, Delhi, or remote opportunities.", "user_stated", 1.0),
            ("skill", "Hands-on experience with Python, C++, SQL, PostgreSQL, and FastAPI.", "user_stated", 1.0),
        ]
        for cat, content, src, conf in memories:
            db.add(
                UserMemory(
                    user_id=user.id,
                    category=cat,
                    content=content,
                    source_type=src,
                    confidence=conf,
                    is_active=True,
                )
            )
        db.commit()
    return user
