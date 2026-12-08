from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base SQLAlchemy declarative class."""


settings = get_settings()

engine = create_engine(
    settings.database_url,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
    pool_timeout=settings.db_pool_timeout,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@lru_cache(maxsize=1)
def has_pgvector_extension() -> bool:
    """Check whether the pgvector extension is installed in the connected PostgreSQL DB."""
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).first()
            return row is not None
    except Exception:
        return False


def uses_pgvector_embedding_column(db: Session) -> bool:
    """Check the jobs column type; the extension may exist while a schema uses arrays."""
    try:
        return bool(
            db.execute(
                text(
                    """
                    SELECT EXISTS (
                        SELECT 1
                        FROM pg_attribute
                        WHERE attrelid = to_regclass('jobs')
                          AND attname = 'embedding'
                          AND attnum > 0
                          AND NOT attisdropped
                          AND format_type(atttypid, atttypmod) LIKE 'vector%'
                    )
                    """
                )
            ).scalar()
        )
    except Exception:
        return False


def clear_pgvector_cache() -> None:
    has_pgvector_extension.cache_clear()
