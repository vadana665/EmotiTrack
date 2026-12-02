"""Recurring theme / potential trigger detection via embeddings and agglomerative clustering."""

from triggers.clustering import agglomerative_cluster, cosine_similarity_matrix, extract_keywords
from triggers.detector import TriggerCluster, TriggerDetectionResult, TriggerDetector, TriggerEntry
from triggers.embedder import (
    EmbeddingUnavailableError,
    SentenceTransformerEmbedder,
    TfidfEmbedder,
    build_embedder,
)

__all__ = [
    "EmbeddingUnavailableError",
    "SentenceTransformerEmbedder",
    "TfidfEmbedder",
    "TriggerCluster",
    "TriggerDetectionResult",
    "TriggerDetector",
    "TriggerEntry",
    "agglomerative_cluster",
    "build_embedder",
    "cosine_similarity_matrix",
    "extract_keywords",
]
