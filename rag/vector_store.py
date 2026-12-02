"""Vector stores: an in-memory NumPy store and a Pinecone-backed store."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol, Sequence

import numpy as np

logger = logging.getLogger(__name__)


class VectorStoreError(RuntimeError):
    """Raised when the vector database is unavailable or misconfigured."""


@dataclass
class VectorMatch:
    id: str
    score: float
    metadata: dict[str, Any]


class VectorStore(Protocol):
    name: str

    def upsert(self, ids: Sequence[str], vectors: np.ndarray, metadata: Sequence[dict[str, Any]]) -> None:  # pragma: no cover
        ...

    def query(self, vector: np.ndarray, top_k: int = 4) -> list[VectorMatch]:  # pragma: no cover
        ...

    def count(self) -> int:  # pragma: no cover
        ...


class InMemoryVectorStore:
    """Cosine-similarity search over vectors held in memory (default, no setup)."""

    name = "in-memory"

    def __init__(self) -> None:
        self._ids: list[str] = []
        self._metadata: list[dict[str, Any]] = []
        self._matrix: np.ndarray | None = None

    def upsert(self, ids: Sequence[str], vectors: np.ndarray, metadata: Sequence[dict[str, Any]]) -> None:
        vectors = np.asarray(vectors, dtype=np.float32)
        for item_id, vector, meta in zip(ids, vectors, metadata):
            if item_id in self._ids:
                idx = self._ids.index(item_id)
                self._metadata[idx] = dict(meta)
                assert self._matrix is not None
                self._matrix[idx] = vector
                continue
            self._ids.append(item_id)
            self._metadata.append(dict(meta))
            self._matrix = vector[None, :] if self._matrix is None else np.vstack([self._matrix, vector])

    def query(self, vector: np.ndarray, top_k: int = 4) -> list[VectorMatch]:
        if self._matrix is None or not len(self._ids):
            return []
        query = np.asarray(vector, dtype=np.float32).ravel()
        norms = np.linalg.norm(self._matrix, axis=1) * (np.linalg.norm(query) or 1.0)
        norms[norms == 0] = 1.0
        scores = (self._matrix @ query) / norms
        order = np.argsort(-scores)[:top_k]
        return [VectorMatch(self._ids[i], float(scores[i]), self._metadata[i]) for i in order]

    def count(self) -> int:
        return len(self._ids)


class PineconeVectorStore:
    """Pinecone index wrapper (pinecone SDK v5+). Only knowledge-base chunks are stored."""

    name = "pinecone"

    def __init__(self, api_key: str, index_name: str, namespace: str = "knowledge-base", index: Any = None) -> None:
        if index is None:
            if not api_key or api_key.startswith("your_"):
                raise VectorStoreError("PINECONE_API_KEY is not configured.")
            try:
                from pinecone import Pinecone
            except ImportError as exc:
                raise VectorStoreError("The pinecone package is not installed.") from exc
            try:
                index = Pinecone(api_key=api_key).Index(index_name)
            except Exception as exc:  # noqa: BLE001
                raise VectorStoreError(f"Could not connect to Pinecone index '{index_name}'.") from exc
        self._index = index
        self.namespace = namespace

    def upsert(self, ids: Sequence[str], vectors: np.ndarray, metadata: Sequence[dict[str, Any]], batch_size: int = 100) -> None:
        items = [
            {"id": i, "values": np.asarray(v, dtype=np.float32).tolist(), "metadata": m}
            for i, v, m in zip(ids, vectors, metadata)
        ]
        try:
            for start in range(0, len(items), batch_size):
                self._index.upsert(vectors=items[start:start + batch_size], namespace=self.namespace)
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError("Pinecone upsert failed.") from exc

    def query(self, vector: np.ndarray, top_k: int = 4) -> list[VectorMatch]:
        try:
            result = self._index.query(
                vector=np.asarray(vector, dtype=np.float32).ravel().tolist(),
                top_k=top_k,
                include_metadata=True,
                namespace=self.namespace,
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError("Pinecone query failed.") from exc
        matches = result["matches"] if isinstance(result, dict) else result.matches
        output = []
        for m in matches:
            get = m.get if isinstance(m, dict) else lambda k, _m=m: getattr(_m, k)
            output.append(VectorMatch(str(get("id")), float(get("score")), dict(get("metadata") or {})))
        return output

    def count(self) -> int:
        try:
            stats = self._index.describe_index_stats()
            namespaces = stats["namespaces"] if isinstance(stats, dict) else stats.namespaces
            ns = namespaces.get(self.namespace)
            if ns is None:
                return 0
            return int(ns["vector_count"] if isinstance(ns, dict) else ns.vector_count)
        except Exception:  # noqa: BLE001
            return -1
