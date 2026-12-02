# EmotiTrack: Automated Emotion Mapping and Mental Health Trend Detection

EmotiTrack is an AI-assisted journaling application. Users write journal entries;
a fine-tuned BERT model predicts emotions and maps them to Plutchik's eight basic
emotions; sentence embeddings group entries into recurring themes; analytics show
how emotions change over time; and a retrieval-augmented chatbot offers grounded,
non-diagnostic guidance. Users can choose to share selected insights with a
therapist, and nothing is shared without explicit confirmation.

> **Important:** EmotiTrack is an informational tool. It is **not** a diagnostic
> tool, **not** a therapist and **not** a crisis service. Emotion labels are AI
> predictions and can be wrong. If you are in danger, contact local emergency
> services (112 in India) or a crisis line such as Tele-MANAS (14416).

---

## Contents

1. [Features](#features)
2. [Tech stack](#tech-stack)
3. [Project structure](#project-structure)
4. [How it works](#how-it-works)
5. [Installation](#installation)
6. [Configuration](#configuration)
7. [Running](#running)
8. [Demo Mode](#demo-mode)
9. [Demo data](#demo-data)
10. [Training and evaluating the model](#training-and-evaluating-the-model)
11. [Testing](#testing)
12. [API overview](#api-overview)
13. [Privacy and therapist sharing](#privacy-and-therapist-sharing)
14. [Security](#security)
15. [Docker](#docker)
16. [Limitations](#limitations)
17. [Future enhancements](#future-enhancements)
18. [Documentation](#documentation)
19. [License](#license)

---

## Features

* **Accounts:** register, log in, log out; bcrypt password hashing; JWT sessions
  with logout revocation; `user` and `therapist` roles.
* **Journaling:** write, list, read and delete private entries.
* **Emotion classification:** BERT fine-tuned on GoEmotions (28 labels), mapped to
  Joy, Trust, Fear, Surprise, Sadness, Disgust, Anger and Anticipation (plus a
  separate Neutral bucket), with confidence and per-category scores.
* **Recurring themes / potential triggers:** sentence-transformer embeddings,
  cosine similarity and agglomerative clustering (threshold 0.70, configurable),
  with keyword labels and associated emotions.
* **Trend analytics:** frequency, distribution, dominant and recent emotion,
  daily and weekly trends, period-over-period change, recurring emotions.
* **Full analysis pipeline:** one call runs validation, classification, themes,
  trends, retrieval and summary generation, returning structured JSON.
* **RAG chatbot:** OpenAI answers grounded in a curated wellbeing knowledge base,
  with citations; in-memory or Pinecone vector store.
* **Safety layer:** crisis language bypasses the LLM and returns crisis resources;
  LLM output is checked for diagnoses, therapist impersonation and medication dosing.
* **Privacy-aware sharing:** users pick Emotion trends, Recurring themes, Weekly
  summary and/or specific journal entries, confirm, and can revoke; therapists
  see only what was shared, labelled AI-generated vs user-written.
* **Demo Mode:** runs without model weights or API keys; every simulated result
  is labelled and never presented as a BERT prediction.
* **Web UI:** dashboard with a Plutchik wheel, timeline and frequency charts,
  journal editor, history, per-entry analysis, trends, themes, chat, sharing and profile.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18, Vite 5, React Router 6, Axios, Recharts, custom SVG charts |
| Backend | FastAPI, Pydantic v2, Uvicorn, SQLAlchemy 2.0, SQLite |
| Auth | PyJWT (HS256), bcrypt |
| Emotion model | Hugging Face Transformers, PyTorch, BERT, GoEmotions |
| Themes | sentence-transformers (`all-MiniLM-L6-v2`), scikit-learn |
| Analytics | NumPy, pandas |
| LLM / RAG | OpenAI Python SDK v1, LangChain text splitters, Pinecone (optional) |
| Testing | pytest, FastAPI TestClient (httpx) |
| Deployment | Docker, Docker Compose, nginx |

## Project structure

```text
EmotiTrack/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app factory, middleware, routers
│   │   ├── config.py            # settings from environment / .env
│   │   ├── api/                 # routers: health, auth, journal, analysis, chat, sharing
│   │   ├── auth/                # hashing, JWT, role dependencies, schemas
│   │   ├── database/            # engine, session, Base
│   │   ├── models/              # users, journal_entries, emotion_analyses, trigger_clusters, shared_insights, revoked_tokens
│   │   ├── schemas/             # request/response models
│   │   ├── services/            # journal, analysis pipeline, insights, chat, AI container
│   │   └── utils/               # error handlers, logging, time helpers
│   ├── scripts/seed_demo.py     # loads labelled DEMO DATA
│   └── tests/                   # pytest suite (offline, mocked models/APIs)
├── emotion/                     # classifier, preprocessing, Plutchik mapping, training   (README inside)
├── triggers/                    # embeddings, clustering, theme detection                (README inside)
├── analytics/                   # statistics and trend reports
├── rag/                         # knowledge base, embeddings, vector stores, chatbot     (README inside)
├── ai/                          # OpenAI wrapper, safety layer
├── evaluation/                  # metrics and evaluation script                          (README inside)
├── data/
│   ├── knowledge_base/          # curated, non-diagnostic articles for RAG
│   ├── demo/                    # synthetic DEMO DATA journal entries
│   └── crisis_resources.json
├── frontend/                    # React app (README inside)
├── docs/                        # architecture, api, database, ai_pipeline, privacy, security, deployment
├── requirements.txt             # full stack
├── requirements-demo.txt        # light install for Demo Mode (no PyTorch)
├── .env.example
├── pytest.ini
├── Dockerfile                   # backend image
├── docker-compose.yml           # frontend + backend + database volume
└── LICENSE
```

## How it works

```text
journal text
  → validation & cleaning
  → BERT (GoEmotions, 28 labels) → Plutchik mapping → primary emotion + confidence
  → sentence embeddings → cosine similarity → agglomerative clustering → recurring themes
  → trend analytics over past entries
  → knowledge-base retrieval (RAG)
  → OpenAI summary + suggestions (no raw journal text sent) → output safety check
  → structured JSON response
```

Details: [docs/ai_pipeline.md](docs/ai_pipeline.md) and [docs/architecture.md](docs/architecture.md).

## Installation

Requirements: **Python 3.10–3.12**, **Node.js 18+** (20 recommended), npm.

```bash
# 1. Get the code
unzip EmotiTrack.zip && cd EmotiTrack

# 2. Python environment
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt     # full stack (PyTorch, Transformers, sentence-transformers)
# or, for a quick demo without large ML downloads:
# pip install -r requirements-demo.txt

# 3. Configuration
cp .env.example .env                # Windows: copy .env.example .env

# 4. Frontend dependencies
cd frontend
cp .env.example .env
npm install
cd ..
```

## Configuration

All settings live in `.env` (never commit it). Key variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DEMO_MODE` | `true` | Allow labelled fallbacks when models or keys are missing |
| `JWT_SECRET_KEY` | none | ≥ 32 chars; required when `DEMO_MODE=false` |
| `DATABASE_URL` | SQLite `emotitrack.db` in the project root | Any SQLAlchemy URL |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Allowed frontend origins |
| `MODEL_NAME` | none | Path or Hub id of the fine-tuned GoEmotions model |
| `EMOTION_MAPPING_PATH` | none | JSON override for the Plutchik mapping |
| `SENTENCE_MODEL_NAME` | `sentence-transformers/all-MiniLM-L6-v2` | Theme embeddings |
| `TRIGGER_SIMILARITY_THRESHOLD` | `0.70` | Cosine similarity for grouping entries |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | none | Chatbot and summaries |
| `VECTOR_STORE` | `memory` | `memory` or `pinecone` |
| `PINECONE_API_KEY`, `PINECONE_INDEX` | none, `emotitrack` | Pinecone settings |
| `RAG_EMBEDDING_PROVIDER` | `auto` | `openai`, `sentence_transformers`, `tfidf` |

Values beginning with `your_` (as in `.env.example`) are treated as not set.
See `.env.example` for the full list.

## Running

**Backend** (terminal 1):

```bash
cd backend
uvicorn app.main:app --reload
```

* API: http://localhost:8000
* Interactive docs: http://localhost:8000/docs
* Health: http://localhost:8000/health

**Frontend** (terminal 2):

```bash
cd frontend
npm run dev
```

Open http://localhost:5173, register an account and start writing.

## Demo Mode

With `DEMO_MODE=true` the app runs end-to-end without any model or key:

| Missing | Demo behaviour | How it is labelled |
| --- | --- | --- |
| `MODEL_NAME` / weights | Transparent keyword heuristic | "Demo Mode … It is not a BERT prediction", `is_demo: true` |
| sentence-transformers | TF-IDF similarity (threshold 0.20) | "lexical TF-IDF (demo fallback)", `is_semantic: false` |
| `OPENAI_API_KEY` | Chat quotes retrieved passages; summaries use a template | `mode: retrieval_only`, "Template summary" |
| Pinecone | In-memory vector store | `/health` |

Set `DEMO_MODE=false` in production: missing components then fail at startup
instead of falling back.

## Demo data

```bash
cd backend
python -m scripts.seed_demo
```

This creates `demo_user` (journal user) and `demo_therapist` (therapist) with the
password `DemoPass123` (override with `DEMO_USER_PASSWORD` /
`DEMO_THERAPIST_PASSWORD`), and 16 synthetic entries spread over the past weeks,
all titled **DEMO DATA**. These accounts are for local demonstration only.

## Training and evaluating the model

```bash
# Fine-tune BERT on GoEmotions (GPU recommended; downloads the dataset)
python -m emotion.train --base-model bert-base-uncased --output-dir models/goemotions-bert

# Use it: in .env
MODEL_NAME=models/goemotions-bert

# Evaluate: accuracy, precision, recall, F1, macro-F1, confusion matrix
python -m evaluation.evaluate_emotion_model --model models/goemotions-bert
```

**No performance figures are claimed in this repository.** Report only the numbers
produced by the evaluation script on your trained model. See `evaluation/README.md`.

## Testing

```bash
# from the project root
pytest
```

The suite (`backend/tests/`) runs offline: models, OpenAI and Pinecone are
replaced with fakes, and a temporary SQLite database is used. No API keys needed.

| File | Covers |
| --- | --- |
| `test_auth.py` | Registration, login, hashing, JWT validation, logout revocation, roles |
| `test_journal.py` | CRUD, validation, ownership (404 for other users), therapist blocked |
| `test_emotion.py` | Mapping, preprocessing, classifier with a mocked transformer, demo labelling |
| `test_triggers.py` | Similarity, clustering threshold, keyword labels, theme detection, API |
| `test_analysis.py` | Trend statistics, period comparison, `/analysis/*` endpoints, crisis handling |
| `test_chat.py` | Input/output safety, crisis bypass, citations, LLM failure fallback, `/chat` |
| `test_sharing.py` | Confirmation required, therapist-only targets, selected sections only, revocation |

## API overview

| Method | Path | Description |
| --- | --- | --- |
| GET | `/health` | Service and dependency status |
| POST | `/auth/register`, `/auth/login`, `/auth/logout` | Authentication |
| GET | `/auth/me` | Current user |
| POST / GET | `/journal` | Create / list entries |
| GET / DELETE | `/journal/{id}` | Read / delete an entry |
| POST | `/analysis/emotion` | Classify text or an entry |
| POST | `/analysis/trigger` | Detect recurring themes |
| GET | `/analysis/triggers` | Last detected themes |
| GET | `/analysis/trends` | Trend report |
| POST | `/analysis/analyze` | Full pipeline |
| POST | `/chat` | RAG chatbot |
| GET | `/insights` | Preview shareable insights |
| POST | `/insights/share` | Share selected insights (requires `confirm: true`) |
| GET | `/shared-insights`, `/shared-insights/{id}` | View shares |
| POST | `/shared-insights/{id}/revoke` | Revoke a share |

Full reference with examples and error codes: [docs/api.md](docs/api.md).

## Privacy and therapist sharing

* Entries are private by default and visible only to their owner.
* Sharing is per therapist, per selection, with explicit confirmation, and is revocable.
* Therapists cannot browse journals; raw text is shared only for entries the user selects.
* Journal text is never stored in the vector database and is not sent to OpenAI
  for summaries; the chatbot receives only aggregated patterns, and only if allowed.
* Logs never contain passwords, tokens, keys or journal text.

See [docs/privacy.md](docs/privacy.md).

## Security

bcrypt hashing, JWT with expiry and revocation, role- and ownership-based access,
Pydantic validation, ORM queries, CORS restrictions, secrets only in environment
variables, and uniform error responses without stack traces. Hardening notes for
production are in [docs/security.md](docs/security.md).

## Docker

```bash
cp .env.example .env
docker compose up --build
```

Frontend at http://localhost:5173, API at http://localhost:8000/docs. The backend
image uses `requirements-demo.txt` by default; use the full ML stack with
`BACKEND_REQUIREMENTS=requirements.txt docker compose up --build`.
See [docs/deployment.md](docs/deployment.md).

## Limitations

* **Model accuracy:** GoEmotions is English Reddit text with strong class imbalance;
  journal language differs, so predictions can be wrong, especially for rare
  emotions, sarcasm, mixed feelings and non-English text.
* **Mapping simplification:** several GoEmotions labels are Plutchik dyads
  (e.g. love, optimism); assigning each to one basic emotion loses nuance.
* **Themes are correlational:** clusters show recurring topics, not causes.
* **Rule-based safety:** keyword/regex crisis detection misses paraphrases and can
  over-trigger; it is a baseline, not a clinical risk assessment.
* **LLM output:** can still be inaccurate despite grounding and output checks.
* **Demo Mode:** the keyword heuristic and TF-IDF fallback are demonstrations only.
* **Scale:** SQLite and in-process models suit a single server; not load-tested.
* **Not clinically validated:** no user studies or clinical evaluation have been performed.

## Future enhancements

* Calibrated confidence and per-user model adaptation with consent.
* Multilingual support (Tamil, Hindi and others) with multilingual encoders.
* A trained risk classifier plus human escalation paths for crisis detection.
* httpOnly cookie sessions, rate limiting, email verification and 2FA.
* Therapist verification and consent-expiry for shares.
* PostgreSQL with Alembic migrations and encryption at rest.
* Mood check-ins, reminders and exportable reports.
* Explainability (token attributions) for emotion predictions.

## Documentation

| Document | Contents |
| --- | --- |
| [docs/architecture.md](docs/architecture.md) | Components, request flow, degradation strategy |
| [docs/api.md](docs/api.md) | Endpoints, examples, error codes |
| [docs/database.md](docs/database.md) | Tables and relationships |
| [docs/ai_pipeline.md](docs/ai_pipeline.md) | Emotion model, themes, trends, RAG, safety |
| [docs/privacy.md](docs/privacy.md) | Privacy model and data flows |
| [docs/security.md](docs/security.md) | Security controls and hardening checklist |
| [docs/deployment.md](docs/deployment.md) | Local, Docker and production deployment |
| `emotion/`, `triggers/`, `rag/`, `evaluation/`, `frontend/` READMEs | Module details |

## License

MIT; see [LICENSE](LICENSE). The GoEmotions dataset is released by Google under
CC BY 4.0; check the licences of any models you download.
