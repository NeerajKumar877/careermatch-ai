from __future__ import annotations

import os

os.environ["ENVIRONMENT"] = "test"
os.environ["DEMO_MODE"] = "false"
os.environ["CAREERMATCH_FAKE_EMBEDDINGS"] = "true"
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://careermatch:careermatch_dev@127.0.0.1:5433/careermatch_test"
)
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from app.core.config import get_settings

get_settings.cache_clear()

from app.core.database import Base, SessionLocal, engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    database_name = make_url(str(engine.url)).database or ""
    if not database_name.endswith("_test"):
        raise RuntimeError(
            f"Tests require a dedicated database whose name ends in '_test'; got {database_name!r}."
        )
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db_session():
    with SessionLocal() as db:
        yield db


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c
