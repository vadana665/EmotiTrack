# Security

## Authentication

* Passwords: minimum 8 characters with a letter and a digit; hashed with **bcrypt**
  (cost 12) after a SHA-256 + base64 pre-hash so passwords longer than bcrypt's
  72-byte limit are not silently truncated.
* Tokens: **JWT HS256** with `sub`, `role`, `exp`, `iat` and a random `jti`.
  Default lifetime 60 minutes (`ACCESS_TOKEN_EXPIRE_MINUTES`).
* Logout adds the `jti` to `revoked_tokens`; revoked tokens are rejected.
* `JWT_SECRET_KEY` must be ≥ 32 characters and is **required** when
  `DEMO_MODE=false`. In demo mode an ephemeral key is generated (sessions reset on restart).
* Login errors are generic ("Incorrect username or password") to avoid account enumeration.

## Authorisation

* Role dependencies: `JournalUser` (role `user`) for journal, analysis, chat and
  sharing creation; `TherapistUser`/`CurrentUser` for reading shares.
* Ownership checks on every entry, analysis and share; cross-user access returns 404.
* A therapist can read a share only if `therapist_id` matches and it is not revoked.

## Input handling

* Pydantic validation on all bodies (lengths, formats, enums).
* Journal text limited to 10 000 characters; chat messages to 2 000; history to 20 turns.
* SQLAlchemy ORM with bound parameters (no string-built SQL).
* React escapes rendered text; no `dangerouslySetInnerHTML` is used.
* Validation errors never echo submitted values.

## Secrets

* All keys come from environment variables / `.env` (git-ignored); `.env.example`
  contains placeholders only. Placeholders starting with `your_` are treated as unset.
* API keys are held as `SecretStr` and never logged or returned by `/health`.
* The frontend has no API keys; OpenAI and Pinecone are only called server-side.

## Transport and headers

* CORS restricted to `CORS_ORIGINS`.
* nginx adds `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
* Use HTTPS (TLS-terminating reverse proxy) in any real deployment.

## Error handling

Uniform JSON errors without stack traces; unexpected errors return an `error_id`
correlated with server logs.

## Known limitations / hardening checklist

* JWT stored in `sessionStorage` is readable by injected scripts; prefer httpOnly,
  SameSite cookies with CSRF protection in production.
* No rate limiting on login; add a limiter (e.g. `slowapi`) or gateway rules.
* No email verification or password reset flow.
* Therapist accounts are self-registered; production needs credential verification.
* Revoked-token rows should be purged periodically after `expires_at`.
* SQLite is single-node; use PostgreSQL with encrypted storage and backups for production.
