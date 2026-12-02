# rag/ — retrieval-augmented chatbot

```text
question -> input safety check -> embed -> vector search (top-k) -> prompt with numbered context
         -> OpenAI chat completion -> output safety check -> reply + citations
```

| File | Responsibility |
| --- | --- |
| `knowledge_base.py` | Loads `data/knowledge_base/*.md` (front matter: title, source, url), splits into chunks with LangChain's `RecursiveCharacterTextSplitter` (paragraph fallback if LangChain is absent) |
| `embeddings.py` | Embedding providers: OpenAI (`text-embedding-3-small`), sentence-transformers, TF-IDF (offline demo) |
| `vector_store.py` | `InMemoryVectorStore` (NumPy cosine search) and `PineconeVectorStore` (Pinecone SDK v5, namespace `knowledge-base`) |
| `retriever.py` | Embeds the query, searches the store, returns `RetrievedChunk` objects with citation metadata |
| `prompts.py` | System prompt (not a therapist, no diagnosis, use only the provided context, cite sources), chat and summary message builders |
| `chatbot.py` | `Chatbot.respond`: safety -> retrieval -> LLM (or extractive demo reply) -> output safety |
| `ingest.py` | `python -m rag.ingest` uploads the knowledge base to Pinecone |

## What is indexed

Only the curated, non-diagnostic knowledge base. **Journal entries are never
embedded into the vector store.** When `use_journal_patterns` is true, the chat
prompt receives a small aggregate (dominant/recent emotion, theme labels, trend
sentence) computed from the user's analyses, never raw journal text.

## Modes

| `mode` | When | Behaviour |
| --- | --- | --- |
| `llm` | OpenAI key configured | Grounded answer with numbered citations, then output safety check |
| `retrieval_only` | No key (demo) or the OpenAI call failed | Short extractive answer from the retrieved passages, labelled with a notice |
| `safety` | Crisis or harmful-request language detected | LLM is **not** called; a supportive message and crisis resources are returned |

## Pinecone

```env
VECTOR_STORE=pinecone
PINECONE_API_KEY=...
PINECONE_INDEX=emotitrack
RAG_EMBEDDING_PROVIDER=openai     # or sentence_transformers
```

Create the index with the embedding dimension (1536 for `text-embedding-3-small`,
384 for `all-MiniLM-L6-v2`), cosine metric, then run `python -m rag.ingest`.
TF-IDF embeddings are refused for Pinecone because their dimension depends on
the corpus. `PINECONE_ENVIRONMENT` is kept for older pod-based setups; the v5
SDK uses only the API key and index name. If Pinecone is unavailable at startup
and `DEMO_MODE=true`, the in-memory store is used instead and `/health` reports it.
