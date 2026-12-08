from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import text

from app.api import routes_agent, routes_auth, routes_jobs, routes_ops, routes_profile
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.retrieval.bm25 import bm25_index

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)

limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        with SessionLocal() as db:
            count = bm25_index.rebuild(db)
            logger.info("startup_bm25_ready", corpus_size=count)
    except Exception as exc:
        logger.warning("startup_bm25_skipped", error=str(exc))
    yield


app = FastAPI(
    title="CareerMatch AI API",
    version="1.0.0",
    description="Agentic job discovery, hybrid retrieval, personalized ranking, and evaluation platform.",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_ctx.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    except Exception as exc:
        logger.exception("unhandled_request_error", path=str(request.url.path), error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error.", "request_id": req_id},
        )
    finally:
        request_id_ctx.reset(token)


@app.get("/health", tags=["health"])
def health_check():
    pg_ok = False
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            pg_ok = True
    except Exception:
        pg_ok = False

    return {
        "status": "ok" if pg_ok else "degraded",
        "postgres": "connected" if pg_ok else "unavailable",
        "environment": settings.environment,
    }


app.include_router(routes_auth.router)
app.include_router(routes_jobs.router)
app.include_router(routes_profile.router)
app.include_router(routes_agent.router)
app.include_router(routes_ops.router)
