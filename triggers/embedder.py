"""Text embedders for trigger detection.

* :class:`SentenceTransformerEmbedder` produces semantic sentence embeddings
  (default ``all-MiniLM-L6-v2``). This is the intended production path.
* :class:`TfidfEmbedder` produces *lexical* TF-IDF vectors. It is only used in
  demo mode when sentence-transformers is unavailable, and results are flagged
  ``is_semantic=False`` so they are not presented as semantic similarity.
"""

from __future__ import annotations

import logging
from typing import Protocol, Sequence

import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingUnavailableError(RuntimeError):
    """Raised when no embedding back-end can be loaded."""


class Embedder(Protocol):
    name: str
    is_semantic: bool

    def embed(self, texts: Sequence[str]) -> np.ndarray:  # pragma: no cover - protocol
        ...


def l2_normalize(matrix: np.ndarray) -> np.ndarray:
    """Row-normalise a matrix; all-zero rows stay zero."""
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class SentenceTransformerEmbedder:
    """Semantic embeddings via the sentence-transformers library."""

    is_semantic = True

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", device: str | None = None) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise EmbeddingUnavailableError("sentence-transformers is not installed.") from exc
        try:
            logger.info("Loading sentence embedding model '%s'", model_name)
            self._model = SentenceTransformer(model_name, device=device)
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingUnavailableError(f"Could not load embedding model '{model_name}': {exc}") from exc
        self.name = model_name

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        vectors = self._model.encode(list(texts), convert_to_numpy=True, normalize_embeddings=True)
        return np.asarray(vectors, dtype=np.float32)


class TfidfEmbedder:
    """Lexical TF-IDF vectors fitted on the batch being embedded (demo fallback)."""

    is_semantic = False
    name = "tfidf-lexical-fallback"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        from sklearn.feature_extraction.text import TfidfVectorizer

        texts = list(texts)
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 1), sublinear_tf=True)
        try:
            matrix = vectorizer.fit_transform(texts).toarray()
        except ValueError:  # every token was a stop word
            return np.zeros((len(texts), 1), dtype=np.float32)
        return l2_normalize(matrix.astype(np.float32))


def build_embedder(model_name: str | None, demo_mode: bool, device: str | None = None) -> SentenceTransformerEmbedder | TfidfEmbedder:
    """Return the semantic embedder, or the TF-IDF fallback when allowed by demo mode."""
    if model_name and not model_name.lower().startswith("your_"):
        try:
            return SentenceTransformerEmbedder(model_name, device=device)
        except EmbeddingUnavailableError as exc:
            if not demo_mode:
                raise
            logger.warning("Sentence embeddings unavailable, using TF-IDF fallback: %s", exc)
    elif not demo_mode:
        raise EmbeddingUnavailableError("SENTENCE_MODEL_NAME is not configured and DEMO_MODE is disabled.")
    return TfidfEmbedder()
