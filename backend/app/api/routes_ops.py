from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_admin_or_demo
from app.core.config import get_settings
from app.core.database import get_db, has_pgvector_extension, uses_pgvector_embedding_column
from app.ingestion.pipeline import (
    fetch_greenhouse_jobs,
    fetch_lever_jobs,
    ingest_job_records,
    ingest_seed_dataset,
)
from app.models.job import Job
from app.models.ops import EvaluationRun, IngestionRun
from app.models.user import User
from app.retrieval.bm25 import bm25_index
from app.retrieval.embeddings import embedding_service
from app.schemas.ops import (
    EvaluationRunRead,
    EvaluationRunRequest,
    IngestionRunRead,
    IngestionRunRequest,
    SystemStatusRead,
)

router = APIRouter(prefix="/api/v1", tags=["developer-ops"])


@router.post("/ingestion/run", response_model=IngestionRunRead)
def run_ingestion(
    payload: IngestionRunRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin_or_demo),
):
    if payload.source == "demo_seed":
        run = ingest_seed_dataset(db)
        return IngestionRunRead.model_validate(run)
    if payload.source == "json_import":
        if not payload.records:
            raise HTTPException(status_code=400, detail="records list is required for json_import.")
        run = ingest_job_records(db, payload.records, source_label="json_import")
        return IngestionRunRead.model_validate(run)
    if payload.source == "greenhouse":
        if not payload.board_token:
            raise HTTPException(status_code=400, detail="board_token is required for greenhouse.")
        records = fetch_greenhouse_jobs(payload.board_token)
        run = ingest_job_records(db, records, source_label=f"greenhouse:{payload.board_token}")
        return IngestionRunRead.model_validate(run)
    if payload.source == "lever":
        if not payload.board_token:
            raise HTTPException(status_code=400, detail="board_token is required for lever.")
        records = fetch_lever_jobs(payload.board_token)
        run = ingest_job_records(db, records, source_label=f"lever:{payload.board_token}")
        return IngestionRunRead.model_validate(run)
    raise HTTPException(status_code=400, detail="Unsupported ingestion source.")


@router.get("/ingestion/status", response_model=list[IngestionRunRead])
def get_ingestion_status(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin_or_demo),
):
    runs = db.scalars(
        select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(15)
    ).all()
    return [IngestionRunRead.model_validate(r) for r in runs]


@router.post("/evaluations/run", response_model=list[EvaluationRunRead])
def trigger_evaluation(
    payload: EvaluationRunRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin_or_demo),
):
    from app.evaluation.runner import run_agent_evaluation, run_retrieval_evaluation

    created: list[EvaluationRunRead] = []
    if payload.eval_type in ("retrieval", "all"):
        ret_run = run_retrieval_evaluation(db, top_k=payload.top_k)
        db.refresh(ret_run)
        created.append(EvaluationRunRead.model_validate(ret_run))
    if payload.eval_type in ("agent", "all"):
        ag_run = run_agent_evaluation(db)
        db.refresh(ag_run)
        created.append(EvaluationRunRead.model_validate(ag_run))
    return created


@router.get("/evaluations", response_model=list[EvaluationRunRead])
def list_evaluations(
    db: Session = Depends(get_db),
):
    runs = db.scalars(
        select(EvaluationRun)
        .options(selectinload(EvaluationRun.results))
        .order_by(EvaluationRun.created_at.desc())
        .limit(10)
    ).all()
    return [EvaluationRunRead.model_validate(r) for r in runs]


@router.get("/system/status", response_model=SystemStatusRead)
def get_system_status(db: Session = Depends(get_db)):
    settings = get_settings()
    pg_ok = False
    try:
        db.execute(text("SELECT 1"))
        pg_ok = True
    except Exception:
        pg_ok = False

    pgvector_ok = has_pgvector_extension() if pg_ok else False
    vector_column_ok = uses_pgvector_embedding_column(db) if pg_ok else False
    vec_backend = "postgres_pgvector_hnsw" if vector_column_ok else "postgres_array_exact_cosine"

    redis_conn: bool | None = None
    if settings.redis_enabled:
        try:
            import redis as redis_lib

            r = redis_lib.from_url(settings.redis_url, socket_timeout=1.5)
            redis_conn = bool(r.ping())
        except Exception:
            redis_conn = False

    active_jobs = db.scalar(select(func.count(Job.id)).where(Job.is_active.is_(True))) or 0
    total_jobs = db.scalar(select(func.count(Job.id))) or 0

    last_ing = db.scalar(
        select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(1)
    )
    last_eval = db.scalar(
        select(EvaluationRun)
        .options(selectinload(EvaluationRun.results))
        .order_by(EvaluationRun.created_at.desc())
        .limit(1)
    )

    llm_model = None
    if settings.llm_provider == "gemini" and settings.gemini_api_key.strip():
        llm_model = settings.gemini_model
    elif settings.llm_provider == "openai" and settings.openai_api_key.strip():
        llm_model = settings.openai_model

    return SystemStatusRead(
        api_status="healthy",
        postgres_connected=pg_ok,
        vector_backend=vec_backend,
        pgvector_enabled=pgvector_ok,
        redis_enabled=settings.redis_enabled,
        redis_connected=redis_conn,
        embedding_model=settings.embedding_model_name,
        embedding_dimension=settings.embedding_dimension,
        embedding_model_loaded=embedding_service.is_loaded,
        llm_provider=settings.llm_provider,
        llm_configured=settings.active_llm_configured,
        llm_model=llm_model,
        active_job_count=int(active_jobs),
        total_job_count=int(total_jobs),
        bm25_corpus_size=bm25_index.corpus_size,
        last_ingestion=IngestionRunRead.model_validate(last_ing) if last_ing else None,
        last_evaluation=EvaluationRunRead.model_validate(last_eval) if last_eval else None,
    )
