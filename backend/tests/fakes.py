"""Offline fakes for OpenAI, transformer models and embeddings."""

from __future__ import annotations

from typing import Any

from ai.safety import load_crisis_resources
from app.services.ai_container import AIServices
from emotion.classifier import DemoPredictor, EmotionClassifier
from rag.chatbot import Chatbot
from rag.embeddings import TfidfEmbeddingProvider
from rag.knowledge_base import chunk_documents, load_knowledge_base
from rag.retriever import Retriever
from rag.vector_store import InMemoryVectorStore
from triggers.detector import TriggerDetector
from triggers.embedder import TfidfEmbedder

from tests.fake_llm import FakeLLM


def build_test_ai(llm: FakeLLM | None = None) -> AIServices:
    retriever = Retriever(TfidfEmbeddingProvider(), InMemoryVectorStore(), top_k=3)
    retriever.index(chunk_documents(load_knowledge_base()))
    llm = llm or FakeLLM(available=False)
    resources = load_crisis_resources()
    return AIServices(
        classifier=EmotionClassifier(DemoPredictor(), is_demo=True),
        trigger_detector=TriggerDetector(TfidfEmbedder(), similarity_threshold=0.2),
        retriever=retriever,
        chatbot=Chatbot(retriever, llm, resources),  # type: ignore[arg-type]
        llm=llm,  # type: ignore[arg-type]
        crisis_resources=resources,
        demo_mode=True,
    )
