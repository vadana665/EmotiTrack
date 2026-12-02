# API reference

Interactive documentation: **http://localhost:8000/docs** (Swagger UI) and `/redoc`.
All endpoints except `/health`, `/auth/register` and `/auth/login` require
`Authorization: Bearer <token>`.

## Errors

Every error uses one shape and never includes stack traces:

```json
{ "success": false, "error": { "code": "not_found", "message": "Journal entry not found." } }
```

| Status | Code | When |
| --- | --- | --- |
| 400 | `bad_request` | Business rule violated (e.g. sharing without `confirm=true`, sharing with yourself) |
| 401 | `http_401` | Missing, invalid, expired or revoked token; wrong credentials |
| 403 | `forbidden` / `http_403` | Role not allowed (therapists cannot use journal, analysis, chat or sharing-creation endpoints) |
| 404 | `not_found` | Resource missing **or owned by someone else** (existence is not leaked) |
| 409 | `conflict` | Username or email already registered |
| 422 | `validation_error` | Invalid request body; `details` lists fields and messages, never the submitted values |
| 422 | `invalid_text` | Journal text empty after cleaning, or too long |
| 429 | `ai_unavailable` | OpenAI rate limit reached |
| 503 | `ai_unavailable`, `model_unavailable`, `embeddings_unavailable`, `vector_store_unavailable` | A dependency is down (only reachable when `DEMO_MODE=false` or at request time for OpenAI) |
| 500 | `database_error` / `internal_error` | Unexpected failure; `internal_error` includes an `error_id` that matches the server log |

## Endpoints

| Method | Path | Role | Description |
| --- | --- | --- | --- |
| GET | `/health` | public | `{"status":"healthy","service":"EmotiTrack", "demo_mode", "dependencies"}` (no secrets) |
| POST | `/auth/register` | public | `{username, email, password, role?}` → user (201) |
| POST | `/auth/login` | public | `{username (or email), password}` → `{access_token, token_type, expires_at, user}` |
| POST | `/auth/logout` | any | Revokes the current token (`jti` denylist) |
| GET | `/auth/me` | any | Current user |
| POST | `/journal` | user | `{content, title?, analyze=true}` → entry with analysis (201) |
| GET | `/journal?limit&offset` | user | `{items, total}`, own entries only |
| GET | `/journal/{id}` | user | Own entry (404 otherwise) |
| DELETE | `/journal/{id}` | user | Deletes entry and analysis (204) |
| POST | `/analysis/emotion` | user | `{text}` (not stored) or `{journal_entry_id}` (stored) → emotion |
| POST | `/analysis/trigger` | user | Re-cluster own entries → recurring themes |
| GET | `/analysis/triggers` | user | Last computed themes |
| GET | `/analysis/trends?days=30` | user | Trend report |
| POST | `/analysis/analyze` | user | Full pipeline: `{text, save?, title?}` or `{journal_entry_id}` |
| POST | `/chat` | user | `{message, history?, use_journal_patterns?}` → RAG reply |
| GET | `/insights?period_start&period_end` | user | Preview shareable insights (shares nothing) |
| POST | `/insights/share` | user | Create a shared insight for a therapist (requires `confirm: true`) |
| GET | `/shared-insights` | any | Therapist: shared with me (active). User: what I shared |
| GET | `/shared-insights/{id}` | any | One insight if visible to the caller |
| POST | `/shared-insights/{id}/revoke` | user (owner) | Revoke therapist access |

## Examples

### Analyse

```http
POST /analysis/analyze
{"text": "I feel nervous whenever I think about deadlines.", "save": true}
```

```json
{
  "success": true,
  "journal_entry_id": 12,
  "emotion": {"primary": "Fear", "primary_emotion": "Fear", "confidence": 0.62, "source_label": "nervousness",
              "all_emotions": [{"emotion": "Fear", "confidence": 0.62}, "..."], "is_demo": true,
              "notice": "Demo Mode: ... It is not a BERT prediction."},
  "themes": ["project deadline"],
  "trend": {"recent_change": "Compared with the previous 7 days: Fear increased from 20% to 60%.",
            "dominant_emotion_30d": "Fear", "entries_30d": 9},
  "summary": "...",
  "summary_source": "template",
  "recommendations": ["..."],
  "sources": [{"title": "Stress management", "source": "...", "url": "...", "score": 0.41}],
  "safety": {"risk_level": "none", "categories": [], "block_llm": false, "resources": []},
  "demo": {"emotion": true, "themes": true, "summary": true},
  "disclaimer": "Emotion labels and themes are AI predictions that may be incorrect. ..."
}
```

(Numbers above are illustrative of the format, not measured results.)

### Share

```http
POST /insights/share
{
  "therapist_username": "demo_therapist",
  "insight_types": ["emotion_trends", "recurring_themes", "journal_entry"],
  "journal_entry_ids": [12],
  "period_start": "2026-09-01", "period_end": "2026-09-30",
  "user_note": "These weeks were exam season.",
  "confirm": true
}
```

The response lists `content` sections, each with `source` = `ai_generated` or `user_written`.

### Chat

```http
POST /chat
{"message": "How can I sleep better before exams?", "history": [], "use_journal_patterns": true}
```

`mode` is `llm`, `retrieval_only` (no LLM configured or LLM error, with `notice`) or
`safety` (crisis language: LLM not called, `crisis_resources` returned).
