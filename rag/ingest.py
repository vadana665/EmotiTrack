"""Index the knowledge base into Pinecone.

    python -m rag.ingest            # uses settings from .env

The in-memory store is built automatically at API start-up and needs no ingestion.
TF-IDF embeddings cannot be used with Pinecone (their dimension depends on the corpus).
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv

from ai.openai_service import OpenAIService
from rag.embeddings import TfidfEmbeddingProvider, build_embedding_provider
from rag.knowledge_base import chunk_documents, load_knowledge_base
from rag.retriever import Retriever
from rag.vector_store import PineconeVectorStore


def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    openai_service = OpenAIService(os.getenv("OPENAI_API_KEY"), os.getenv("OPENAI_MODEL"),
                                   embedding_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"))
    embedder = build_embedding_provider(os.getenv("RAG_EMBEDDING_PROVIDER", "auto"), openai_service,
                                        os.getenv("SENTENCE_MODEL_NAME"), demo_mode=False)
    if isinstance(embedder, TfidfEmbeddingProvider):
        raise SystemExit("Pinecone requires OpenAI or sentence-transformers embeddings.")
    store = PineconeVectorStore(os.getenv("PINECONE_API_KEY", ""), os.getenv("PINECONE_INDEX", "emotitrack"),
                                os.getenv("PINECONE_NAMESPACE", "knowledge-base"))
    chunks = chunk_documents(load_knowledge_base(os.getenv("KNOWLEDGE_BASE_DIR") or None))
    count = Retriever(embedder, store).index(chunks)
    print(f"Indexed {count} chunks into Pinecone index '{os.getenv('PINECONE_INDEX', 'emotitrack')}' with {embedder.name}.")


if __name__ == "__main__":
    main()
