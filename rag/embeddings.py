"""Embedding providers for RAG retrieval.

The same provider must embed both the knowledge base and queries so vectors
live in the same space. Journal entries are never sent to the vector store.
"""

from __future__ import annotations

import logging
from typing import Protocol, Sequence

import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingProvider(Protocol):
    name: str
    is_semantic: bool

    def fit(self, corpus: Sequence[str]) -> None:  # pragma: no cover - protocol
        ...

    def embed(self, texts: Sequence[str]) -> np.ndarray:  # pragma: no cover - protocol
        ...


class OpenAIEmbeddingProvider:
    """Embeddings from the OpenAI API (e.g. text-embedding-3-small)."""

    is_semantic = True

    def __init__(self, openai_service) -> None:  # type: ignore[no-untyped-def]
        self._service = openai_service
        self.name = f"openai:{openai_service.embedding_model}"

    def fit(self, corpus: Sequence[str]) -> None:
        return None

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        return np.asarray(self._service.embed(list(texts)), dtype=np.float32)


class SentenceTransformerEmbeddingProvider:
    """Local semantic embeddings via sentence-transformers."""

    is_semantic = True

    def __init__(self, model_name: str, device: str | None = None) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name, device=device)
        self.name = f"sentence-transformers:{model_name}"

    def fit(self, corpus: Sequence[str]) -> None:
        return None

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        return np.asarray(self._model.encode(list(texts), normalize_embeddings=True), dtype=np.float32)


class TfidfEmbeddingProvider:
    """Lexical TF-IDF vectors fitted on the knowledge base (demo/offline fallback)."""

    is_semantic = False
    name = "tfidf-lexical-fallback"

    def __init__(self) -> None:
        from sklearn.feature_extraction.text import TfidfVectorizer

        self._vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        self._fitted = False

    def fit(self, corpus: Sequence[str]) -> None:
        self._vectorizer.fit(list(corpus))
        self._fitted = True

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        if not self._fitted:
            raise RuntimeError("TfidfEmbeddingProvider.fit() must be called before embed().")
        return self._vectorizer.transform(list(texts)).toarray().astype(np.float32)


def build_embedding_provider(
    preference: str,
    openai_service=None,  # type: ignore[no-untyped-def]
    sentence_model: str | None = None,
    demo_mode: bool = True,
) -> EmbeddingProvider:
    """Choose an embedding provider.

    ``preference`` is ``auto`` | ``openai`` | ``sentence_transformers`` | ``tfidf``.
    ``auto`` tries OpenAI, then sentence-transformers, then TF-IDF (demo mode only).
    """
    order = {
        "auto": ["openai", "sentence_transformers", "tfidf"],
        "openai": ["openai"],
        "sentence_transformers": ["sentence_transformers"],
        "tfidf": ["tfidf"],
    }.get(preference, ["openai", "sentence_transformers", "tfidf"])
    for option in order:
        try:
            if option == "openai" and openai_service is not None and openai_service.available:
                return OpenAIEmbeddingProvider(openai_service)
            if option == "sentence_transformers" and sentence_model and not sentence_model.startswith("your_"):
                return SentenceTransformerEmbeddingProvider(sentence_model)
            if option == "tfidf" and (demo_mode or preference == "tfidf"):
                return TfidfEmbeddingProvider()
        except Exception as exc:  # noqa: BLE001 - try next provider
            logger.warning("RAG embedding provider '%s' unavailable: %s", option, exc)
    raise RuntimeError(f"No RAG embedding provider available for preference '{preference}'.")
