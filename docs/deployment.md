# Deployment

## Local (development)

```bash
# Backend (from the project root)
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt   # or requirements-demo.txt for a light demo install
cp .env.example .env
cd backend
uvicorn app.main:app --reload     # http://localhost:8000/docs

# Frontend (second terminal)
cd frontend
cp .env.example .env
npm install
npm run dev                       # http://localhost:5173
```

Optional demo data: `cd backend && python -m scripts.seed_demo`.

## Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

| Service | Purpose | Port |
| --- | --- | --- |
| `database` | Prepares the named volume `emotitrack-data` holding the SQLite file | none |
| `backend` | FastAPI (demo requirements by default) | 8000 |
| `frontend` | Static React build served by nginx | 5173 → 80 |

Full AI stack in Docker (large image, PyTorch included):

```bash
BACKEND_REQUIREMENTS=requirements.txt docker compose up --build
```

Mount a trained model and point `MODEL_NAME` at it, e.g. add
`- ./models:/srv/emotitrack/models:ro` under `backend.volumes` and set
`MODEL_NAME=/srv/emotitrack/models/goemotions-bert` in `.env`.

## Production checklist

1. `DEMO_MODE=false` so missing models or keys fail loudly instead of falling back.
2. Strong `JWT_SECRET_KEY`; set `ENVIRONMENT=production`.
3. Configure `MODEL_NAME`, `OPENAI_API_KEY`, `OPENAI_MODEL`; optionally Pinecone
   (`VECTOR_STORE=pinecone`, then `python -m rag.ingest`).
4. Replace SQLite with PostgreSQL and add Alembic migrations.
5. HTTPS via a reverse proxy; restrict `CORS_ORIGINS` to the real frontend origin.
6. `PRELOAD_MODELS=true` so the first request doesn't wait for model loading.
7. Run several Uvicorn workers behind the proxy only after moving off SQLite
   (each worker loads its own model copy, so size memory accordingly: BERT-base ≈ 0.5 GB).
8. Verify `data/crisis_resources.json` for your region.
9. Set up log shipping and monitoring on `/health`.

## GPU

Install a CUDA build of PyTorch and set `MODEL_DEVICE=cuda` (or leave empty to
auto-detect). Training is strongly recommended on a GPU; CPU inference is fine for
a single user.
