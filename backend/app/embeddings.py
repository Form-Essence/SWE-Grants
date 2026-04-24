"""Local embeddings via sentence-transformers.

All embedding runs on this machine; no external embedding APIs.

Use `get_embedder()` to obtain the configured singleton.
"""
from __future__ import annotations

import logging
from functools import lru_cache
from typing import Protocol

from .config import get_settings

log = logging.getLogger(__name__)


class Embedder(Protocol):
    dim: int
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def embed_one(self, text: str) -> list[float]: ...


class LocalEmbedder:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        log.info("loading local embedding model: %s", model_name)
        self._model = SentenceTransformer(model_name)
        self.dim = int(self._model.get_sentence_embedding_dimension())
        self.name = f"local:{model_name}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [v.tolist() for v in vectors]

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    return LocalEmbedder(get_settings().embedder.model)


def grant_text(g: dict) -> str:
    """Compose the text used for embedding a grant."""
    parts = [
        g.get("title") or "",
        g.get("agency") or "",
        g.get("summary") or "",
        g.get("description") or "",
    ]
    return "\n".join(p for p in parts if p)[:8000]
