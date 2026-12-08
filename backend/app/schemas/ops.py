from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class IngestionRunRequest(BaseModel):
    source: Literal["demo_seed", "json_import", "greenhouse", "lever"] = "demo_seed"
    board_token: str | None = Field(default=None, max_length=120)
    records: list[dict[str, Any]] | None = None


class IngestionRunRead(BaseModel):
    id: int
    source: str
    status: str
    records_fetched: int
    records_inserted: int
    records_updated: int
    records_skipped: int
    embeddings_computed: int
    embedding_model: str | None = None
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class EvaluationRunRequest(BaseModel):
    eval_type: Literal["retrieval", "agent", "all"] = "retrieval"
    top_k: int = Field(default=10, ge=1, le=25)


class EvaluationResultRead(BaseModel):
    id: int
    mode: str
    query_id: str
    query_text: str
    precision_at_k: float | None = None
    recall_at_k: float | None = None
    mrr: float | None = None
    ndcg_at_k: float | None = None
    latency_ms: float | None = None
    passed: bool | None = None
    details_json: dict[str, Any] = Field(default_factory=dict)

    model_config = {"from_attributes": True}


class EvaluationRunRead(BaseModel):
    id: int
    eval_type: str
    dataset_name: str
    sample_count: int
    top_k: int
    metrics_json: dict[str, Any] = Field(default_factory=dict)
    status: str
    created_at: datetime
    results: list[EvaluationResultRead] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class SystemStatusRead(BaseModel):
    api_status: str
    postgres_connected: bool
    vector_backend: str
    pgvector_enabled: bool
    redis_enabled: bool
    redis_connected: bool | None = None
    embedding_model: str
    embedding_dimension: int
    embedding_model_loaded: bool
    llm_provider: str
    llm_configured: bool
    llm_model: str | None = None
    active_job_count: int
    total_job_count: int
    bm25_corpus_size: int
    last_ingestion: IngestionRunRead | None = None
    last_evaluation: EvaluationRunRead | None = None
