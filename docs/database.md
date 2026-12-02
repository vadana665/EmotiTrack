# Database

SQLite by default (`emotitrack.db` in the project root, or `/data/emotitrack.db` in Docker).
Any SQLAlchemy 2.0 URL works through `DATABASE_URL` (e.g. PostgreSQL:
`postgresql+psycopg://user:pass@host/emotitrack`, after installing the driver).
Tables are created on startup by `init_db()`; for schema changes in production add
Alembic migrations. SQLite foreign keys are enabled with `PRAGMA foreign_keys=ON`,
so deletes cascade.

## Tables

### users
| Column | Type | Notes |
| --- | --- | --- |
| id | integer PK | |
| username | varchar(50) unique | `^[A-Za-z0-9_.-]+$` |
| email | varchar(255) unique | stored lower-case |
| password_hash | varchar(255) | bcrypt of a SHA-256 pre-hash; the plain password is never stored or logged |
| role | varchar(20) | `user` or `therapist` |
| is_active | boolean | inactive accounts cannot log in or receive shares |
| created_at | timestamptz | UTC |

### journal_entries
| Column | Type | Notes |
| --- | --- | --- |
| id | integer PK | |
| user_id | FK users.id, cascade | owner; every query filters by it |
| title | varchar(200) null | |
| content | text | the raw entry; never logged, never sent to the vector DB |
| created_at | timestamptz, indexed | |

### emotion_analyses (one-to-one with journal_entries)
| Column | Type | Notes |
| --- | --- | --- |
| id | integer PK | |
| journal_entry_id | FK journal_entries.id unique, cascade | |
| primary_emotion | varchar(32), indexed | Plutchik category or `Neutral` |
| source_emotion | varchar(32) | top GoEmotions label |
| confidence | float | probability of the top label |
| all_emotions | JSON | `[{emotion, confidence}]` for all categories |
| model_name | varchar(200) | model id, or `demo-keyword-heuristic` |
| is_demo | boolean | true when produced by the demo heuristic |
| created_at | timestamptz | |

### trigger_clusters
Latest recurring themes per user (replaced on each `POST /analysis/trigger`).
| Column | Type | Notes |
| --- | --- | --- |
| id, user_id | | user_id FK, cascade |
| label | varchar(120) | theme label, e.g. "project deadline" |
| frequency | integer | number of entries in the theme |
| keywords, entry_ids, associated_emotions | JSON | **no raw journal text** |
| cohesion | float | mean pairwise cosine similarity |
| is_semantic | boolean | false for the TF-IDF demo fallback |
| created_at | timestamptz | |

### shared_insights
| Column | Type | Notes |
| --- | --- | --- |
| id | integer PK | |
| user_id | FK users.id | owner (the sharer) |
| therapist_id | FK users.id | the only therapist who can read it |
| title | varchar(200) | |
| content | JSON | snapshot of the selected sections, each with `source` = `ai_generated` / `user_written` |
| insight_types | JSON | e.g. `["emotion_trends", "journal_entry"]` |
| period_start, period_end | timestamptz | period covered |
| revoked | boolean | revoked insights are hidden from the therapist |
| created_at, shared_at | timestamptz | |

Content is a snapshot: later journal edits or deletions do not change what was
shared, and deleting the owner's account cascades to their shares.

### revoked_tokens
| Column | Type | Notes |
| --- | --- | --- |
| jti | varchar(64) unique | JWT id revoked by `/auth/logout` |
| expires_at | timestamptz | after this the row can be purged |
| revoked_at | timestamptz | |

## Relationships

```text
users 1---* journal_entries 1---1 emotion_analyses
users 1---* trigger_clusters
users 1---* shared_insights *---1 users (therapist)
```
