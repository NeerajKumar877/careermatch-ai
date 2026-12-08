from __future__ import annotations

import hashlib
import os
import threading
from typing import Iterable

import numpy as np

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    """Thread-safe embedding service using SentenceTransformers (all-MiniLM-L6-v2, 384-d).

    Supports deterministic unit-test mode when `CAREERMATCH_FAKE_EMBEDDINGS=true`
    so CI/unit tests without HuggingFace network access remain reproducible.
    """

    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()
        self._loaded = False

    @property
    def model_name(self) -> str:
        return get_settings().embedding_model_name

    @property
    def dimension(self) -> int:
        return get_settings().embedding_dimension

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def _use_fake_embeddings(self) -> bool:
        return os.getenv("CAREERMATCH_FAKE_EMBEDDINGS", "false").lower() == "true"

    def _get_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer

                    logger.info("loading_embedding_model", model_name=self.model_name)
                    self._model = SentenceTransformer(self.model_name)
                    self._loaded = True
        return self._model

    def warmup(self) -> None:
        if not self._use_fake_embeddings():
            self._get_model()
        else:
            self._loaded = True

    def _deterministic_test_vector(self, text: str) -> list[float]:
        """Deterministic bag-of-ngrams projection for isolated unit tests only."""
        dim = self.dimension
        vec = np.zeros(dim, dtype=np.float32)
        tokens = [t for t in text.lower().split() if t]
        if not tokens:
            vec[0] = 1.0
            return vec.tolist()
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "little") % dim
            sign = 1.0 if (digest[4] % 2 == 0) else -1.0
            vec[idx] += sign
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return [float(x) for x in vec]

    def embed_texts(self, texts: Iterable[str]) -> list[list[float]]:
        text_list = list(texts)
        if not text_list:
            return []
        if self._use_fake_embeddings():
            self._loaded = True
            return [self._deterministic_test_vector(t) for t in text_list]

        model = self._get_model()
        vectors = model.encode(
            text_list,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [[float(x) for x in row] for row in vectors]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


embedding_service = EmbeddingService()


def build_job_embedding_text(
    *,
    title: str,
    company_name: str,
    description: str,
    responsibilities: list[str],
    requirements: list[str],
    skills: list[str],
    location: str,
    work_mode: str,
    employment_type: str,
) -> str:
    """Compose a rich semantic document representation of a job posting."""
    parts = [
        f"Title: {title}",
        f"Company: {company_name}",
        f"Location: {location} ({work_mode}, {employment_type})",
        f"Required Skills: {', '.join(skills)}",
        f"Description: {description}",
    ]
    if responsibilities:
        parts.append("Responsibilities: " + " ".join(responsibilities))
    if requirements:
        parts.append("Requirements: " + " ".join(requirements))
    return "\n".join(parts)
