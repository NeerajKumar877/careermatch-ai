from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "careermatch",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


@celery_app.task(name="careermatch.run_seed_ingestion")
def task_run_seed_ingestion() -> dict:
    from app.core.database import SessionLocal
    from app.ingestion.pipeline import ingest_seed_dataset

    with SessionLocal() as db:
        run = ingest_seed_dataset(db)
        return {
            "run_id": run.id,
            "status": run.status,
            "inserted": run.records_inserted,
            "updated": run.records_updated,
        }


@celery_app.task(name="careermatch.run_retrieval_eval")
def task_run_retrieval_eval(top_k: int = 10) -> dict:
    from app.core.database import SessionLocal
    from app.evaluation.runner import run_retrieval_evaluation

    with SessionLocal() as db:
        run = run_retrieval_evaluation(db, top_k=top_k)
        return {"run_id": run.id, "metrics": run.metrics_json}
