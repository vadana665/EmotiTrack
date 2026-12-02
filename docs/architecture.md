# Architecture

## Components

```text
 Browser (React SPA, Vite)
   |  HTTPS + JWT Bearer
   v
 FastAPI app (backend/app)
   |-- api/        routers: health, auth, journal, analysis, chat, sharing
   |-- auth/       bcrypt hashing, JWT issue/verify, role dependencies
   |-- services/   journal, analysis pipeline, insights/sharing, chat, AI container
   |-- models/     SQLAlchemy ORM tables          --> SQLite (or any SQLAlchemy DB)
   |-- utils/      error handlers, privacy-safe logging, UTC helpers
   |
   +--> AI packages (framework-independent, project root)
        emotion/    BERT/GoEmotions classifier + Plutchik mapping
        triggers/   sentence embeddings + agglomerative clustering
        analytics/  frequency, distribution, daily/weekly trends, change detection
        rag/        knowledge base, embeddings, vector store, retriever, prompts, chatbot
        ai/         OpenAI service wrapper, input/output safety layer
                       |               |
                       v               v
                 OpenAI API      Pinecone (optional)
```

The AI packages have no FastAPI or database imports, so they can be unit-tested,
reused in notebooks and evaluated on their own. The backend adds persistence,
authentication, authorisation and HTTP.

## Request flow: `POST /analysis/analyze`

1. **Validation** (Pydantic + `emotion.preprocessing.validate_text`): non-empty, ≤ 10 000 chars.
2. **Persist** the entry if `save=true` (owner = current user).
3. **Input safety** (`ai.safety.check_input`): crisis / distress / diagnosis-request detection.
4. **Emotion classification** (`EmotionClassifier.classify`), stored in `emotion_analyses`.
5. **Theme detection** over the user's entries (`TriggerDetector.detect`), stored in `trigger_clusters`.
6. **Trend analysis** over the last 30 days (`analytics.build_trend_report`).
7. **RAG context**: an emotion-specific query retrieves knowledge-base passages.
8. **Summary**: OpenAI structured JSON output (summary + recommendations) built from
   the emotion label, theme labels and trend sentence only; **the journal text is not sent**.
   Output passes `check_output`. Without an API key a labelled template summary is used.
   Crisis text skips the LLM and returns a safety message with crisis resources.
9. **Response** with `demo` flags stating which parts were simulated.

## AI container and dependency injection

`app/services/ai_container.py` builds one `AIServices` object (classifier, trigger
detector, retriever, chatbot, LLM client, crisis resources) lazily on first use or
at startup when `PRELOAD_MODELS=true`. Routers receive it through the FastAPI
dependency `get_ai_services`; tests override that dependency with offline fakes
(`backend/tests/fakes.py`), so no model download or API key is needed.

## Degradation strategy

| Component | Preferred | Fallback (only when `DEMO_MODE=true`) | Label shown |
| --- | --- | --- | --- |
| Emotion model | Fine-tuned BERT (`MODEL_NAME`) | Keyword heuristic | "Demo Mode … not a BERT prediction" |
| Theme embeddings | sentence-transformers | TF-IDF vectors | "lexical TF-IDF (demo fallback)" |
| RAG embeddings | OpenAI / sentence-transformers | TF-IDF | `/health` status |
| Vector store | Pinecone | In-memory NumPy | `/health` status |
| LLM | OpenAI | Extractive retrieval reply / template summary | `mode: retrieval_only`, "Template summary" |

With `DEMO_MODE=false`, a missing model or misconfigured Pinecone is a startup
error instead of a silent fallback. An OpenAI outage at request time always falls
back to retrieval-only replies (flagged) rather than failing the request.
