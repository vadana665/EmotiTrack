"""Password hashing (bcrypt) and JWT creation/verification (PyJWT).

bcrypt is used directly rather than through passlib, which is unmaintained and
incompatible with bcrypt >= 4.1. Passwords are pre-hashed with SHA-256 and
base64-encoded so inputs longer than bcrypt's 72-byte limit are not silently
truncated (the base64 digest is 44 bytes and contains no NUL bytes).
"""

from __future__ import annotations

import base64
import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.config import get_settings

BCRYPT_ROUNDS = 12


def _prehash(password: str) -> bytes:
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int, role: str, expires_minutes: int | None = None) -> tuple[str, datetime]:
    """Return a signed JWT and its expiry time."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": str(user_id), "role": role, "iat": now, "exp": expires, "jti": uuid.uuid4().hex, "type": "access"}
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.JWT_ALGORITHM)
    return token, expires


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify signature and expiry. Raises ``jwt.PyJWTError`` on failure."""
    settings = get_settings()
    payload = jwt.decode(
        token, settings.jwt_secret, algorithms=[settings.JWT_ALGORITHM], options={"require": ["exp", "sub", "jti"]}
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Wrong token type")
    return payload
