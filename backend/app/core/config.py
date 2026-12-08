from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Typed application configuration loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CareerMatch AI"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    demo_mode: bool = True
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    database_url: str = (
        "postgresql+psycopg://careermatch:careermatch_dev@127.0.0.1:5432/careermatch"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 15
    db_pool_timeout: int = 30

    # Auth
    jwt_secret_key: str = "local-dev-secret-careermatch-2026-not-for-prod"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440

    # Embeddings & Reranking
    embedding_model_name: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    enable_cross_encoder: bool = False
    cross_encoder_model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Retrieval & Ranking
    rrf_k: int = Field(default=60, ge=1)
    ranking_weight_retrieval: float = 0.40
    ranking_weight_skills: float = 0.30
    ranking_weight_experience: float = 0.15
    ranking_weight_preferences: float = 0.10
    ranking_weight_freshness: float = 0.05

    # LLM Provider
    llm_provider: Literal["gemini", "openai", "none"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 30
    agent_max_iterations: int = 6

    # Optional Redis / Celery
    redis_enabled: bool = False
    redis_url: str = "redis://127.0.0.1:6379/0"
    celery_broker_url: str = "redis://127.0.0.1:6379/1"
    celery_result_backend: str = "redis://127.0.0.1:6379/2"

    # Paths
    data_dir: Path = Field(default=ROOT_DIR / "data")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def active_llm_configured(self) -> bool:
        if self.llm_provider == "gemini":
            return bool(self.gemini_api_key.strip())
        if self.llm_provider == "openai":
            return bool(self.openai_api_key.strip())
        return False


@lru_cache
def get_settings() -> Settings:
    return Settings()
