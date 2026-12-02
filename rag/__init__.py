"""Retrieval-Augmented Generation over a small, non-diagnostic wellbeing knowledge base."""

from rag.chatbot import ChatResponse, Chatbot
from rag.embeddings import (
    EmbeddingProvider,
    OpenAIEmbeddingProvider,
    SentenceTransformerEmbeddingProvider,
    TfidfEmbeddingProvider,
    build_embedding_provider,
)
from rag.knowledge_base import KnowledgeChunk, chunk_documents, load_knowledge_base
from rag.retriever import RetrievedChunk, Retriever
from rag.vector_store import InMemoryVectorStore, PineconeVectorStore, VectorStore, VectorStoreError

__all__ = [
    "ChatResponse",
    "Chatbot",
    "EmbeddingProvider",
    "InMemoryVectorStore",
    "KnowledgeChunk",
    "OpenAIEmbeddingProvider",
    "PineconeVectorStore",
    "RetrievedChunk",
    "Retriever",
    "SentenceTransformerEmbeddingProvider",
    "TfidfEmbeddingProvider",
    "VectorStore",
    "VectorStoreError",
    "build_embedding_provider",
    "chunk_documents",
    "load_knowledge_base",
]
