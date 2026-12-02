"""Retriever: embed a query and fetch the most relevant knowledge-base chunks."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass

from rag.embeddings import EmbeddingProvider
from rag.knowledge_base import KnowledgeChunk
from rag.vector_store import VectorStore, VectorStoreError

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    id: str
    text: str
    title: str
    source: str
    url: str
    topic: str
    score: float

    def citation(self) -> dict[str, str | float]:
        return {"title": self.title, "source": self.source, "url": self.url, "score": round(self.score, 4)}

    def to_dict(self) -> dict:
        return asdict(self)


class Retriever:
    """Wraps an embedding provider and a vector store."""

    def __init__(self, embedder: EmbeddingProvider, store: VectorStore, top_k: int = 4, min_score: float = 0.05) -> None:
        self.embedder = embedder
        self.store = store
        self.top_k = top_k
        self.min_score = min_score

    def index(self, chunks: list[KnowledgeChunk]) -> int:
        """Embed and upsert chunks; returns how many were indexed."""
        if not chunks:
            return 0
        texts = [c.text for c in chunks]
        self.embedder.fit(texts)
        vectors = self.embedder.embed(texts)
        self.store.upsert([c.id for c in chunks], vectors, [c.metadata for c in chunks])
        logger.info("Indexed %d knowledge chunks into %s using %s", len(chunks), self.store.name, self.embedder.name)
        return len(chunks)

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        """Return chunks above ``min_score``. Vector-store failures return an empty list."""
        try:
            vector = self.embedder.embed([query])[0]
            matches = self.store.query(vector, top_k or self.top_k)
        except VectorStoreError as exc:
            logger.error("Retrieval failed: %s", exc)
            return []
        return [
            RetrievedChunk(
                id=m.id,
                text=str(m.metadata.get("text", "")),
                title=str(m.metadata.get("title", "")),
                source=str(m.metadata.get("source", "")),
                url=str(m.metadata.get("url", "")),
                topic=str(m.metadata.get("topic", "")),
                score=m.score,
            )
            for m in matches
            if m.score >= self.min_score
        ]
