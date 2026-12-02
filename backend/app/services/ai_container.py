"""Builds and caches the AI components (dependency-injected into routes).

Components are created lazily on first use (or at start-up if
``PRELOAD_MODELS=true``) because loading transformer models is slow.
Tests override :func:`get_ai_services` with lightweight fakes.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Any

from ai.openai_service import OpenAIService
from ai.safety import load_crisis_resources
from app.config import Settings, get_settings
from emotion.classifier import EmotionClassifier, build_classifier
from rag.chatbot import Chatbot
from rag.embeddings import TfidfEmbeddingProvider, build_embedding_provider
from rag.knowledge_base import chunk_documents, load_knowledge_base
from rag.retriever import Retriever
from rag.vector_store import InMemoryVectorStore, PineconeVectorStore, VectorStoreError
from triggers.detector import TriggerDetector
from triggers.embedder import build_embedder

logger = logging.getLogger(__name__)


@dataclass
class AIServices:
    classifier: EmotionClassifier
    trigger_detector: TriggerDetector
    retriever: Retriever
    chatbot: Chatbot
    llm: OpenAIService
    crisis_resources: list[dict[str, str]]
    demo_mode: bool

    def status(self) -> dict[str, Any]:
        """Dependency status for /health (no secrets)."""
        return {
            "demo_mode": self.demo_mode,
            "emotion_model": {"mode": "demo" if self.classifier.is_demo else "model", "name": self.classifier.model_name},
            "trigger_embeddings": {
                "name": getattr(self.trigger_detector.embedder, "name", "unknown"),
                "semantic": bool(getattr(self.trigger_detector.embedder, "is_semantic", False)),
                "similarity_threshold": self.trigger_detector.similarity_threshold,
            },
            "rag": {"vector_store": self.retriever.store.name, "embeddings": self.retriever.embedder.name},
            "llm": {"configured": self.llm.available, "model": self.llm.model if self.llm.available else None},
        }


def _build_retriever(settings: Settings, llm: OpenAIService) -> Retriever:
    embedder = build_embedding_provider(
        settings.RAG_EMBEDDING_PROVIDER, llm, settings.SENTENCE_MODEL_NAME, demo_mode=settings.DEMO_MODE
    )
    if settings.VECTOR_STORE == "pinecone":
        try:
            if isinstance(embedder, TfidfEmbeddingProvider):
                raise VectorStoreError("Pinecone requires OpenAI or sentence-transformers embeddings.")
            store = PineconeVectorStore(settings.secret("PINECONE_API_KEY") or "", settings.PINECONE_INDEX,
                                        settings.PINECONE_NAMESPACE)
            logger.info("Using Pinecone index '%s' (run `python -m rag.ingest` to populate it)", settings.PINECONE_INDEX)
            return Retriever(embedder, store, top_k=settings.RAG_TOP_K)
        except VectorStoreError as exc:
            if not settings.DEMO_MODE:
                raise
            logger.warning("Pinecone unavailable, using in-memory vector store: %s", exc)
    retriever = Retriever(embedder, InMemoryVectorStore(), top_k=settings.RAG_TOP_K)
    retriever.index(chunk_documents(load_knowledge_base(settings.KNOWLEDGE_BASE_DIR)))
    return retriever


def build_ai_services(settings: Settings | None = None) -> AIServices:
    settings = settings or get_settings()
    classifier = build_classifier(
        settings.MODEL_NAME, settings.DEMO_MODE, settings.EMOTION_MAPPING_PATH, settings.EMOTION_ACTIVATION, settings.MODEL_DEVICE
    )
    embedder = build_embedder(settings.SENTENCE_MODEL_NAME, settings.DEMO_MODE, settings.MODEL_DEVICE)
    threshold = settings.TRIGGER_SIMILARITY_THRESHOLD if embedder.is_semantic else settings.TRIGGER_FALLBACK_SIMILARITY_THRESHOLD
    detector = TriggerDetector(embedder, similarity_threshold=threshold, min_cluster_size=settings.TRIGGER_MIN_CLUSTER_SIZE)
    llm = OpenAIService(
        settings.secret("OPENAI_API_KEY"), settings.OPENAI_MODEL, settings.OPENAI_EMBEDDING_MODEL,
        settings.OPENAI_TIMEOUT, settings.OPENAI_MAX_RETRIES,
    )
    retriever = _build_retriever(settings, llm)
    resources = load_crisis_resources(settings.CRISIS_RESOURCES_PATH)
    chatbot = Chatbot(retriever, llm, resources)
    logger.info("AI services ready (demo_mode=%s, emotion=%s)", settings.DEMO_MODE, classifier.model_name)
    return AIServices(classifier, detector, retriever, chatbot, llm, resources, settings.DEMO_MODE)


_services: AIServices | None = None
_lock = threading.Lock()


def get_ai_services() -> AIServices:
    """FastAPI dependency returning the process-wide AI services."""
    global _services
    if _services is None:
        with _lock:
            if _services is None:
                _services = build_ai_services()
    return _services


def peek_ai_services() -> AIServices | None:
    """Return services if already built (used by /health to avoid loading models)."""
    return _services


def reset_ai_services() -> None:
    global _services
    _services = None
