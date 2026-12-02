"""FastAPI dependencies for authenticated users and role checks."""

from __future__ import annotations

from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token
from app.database.session import get_db
from app.models import RevokedToken, User

bearer_scheme = HTTPBearer(auto_error=False, description="Paste the access_token from /auth/login")

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or expired authentication token.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_token_payload(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _UNAUTHORIZED
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise _UNAUTHORIZED from None
    if db.scalar(select(RevokedToken.id).where(RevokedToken.jti == payload["jti"])) is not None:
        raise _UNAUTHORIZED
    return payload


def get_current_user(
    payload: Annotated[dict[str, Any], Depends(get_token_payload)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError):
        raise _UNAUTHORIZED from None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _UNAUTHORIZED
    return user


def require_role(role: str):  # type: ignore[no-untyped-def]
    """Dependency factory restricting an endpoint to one role."""

    def _checker(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role != role:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"This action requires the '{role}' role.")
        return user

    return _checker


CurrentUser = Annotated[User, Depends(get_current_user)]
JournalUser = Annotated[User, Depends(require_role("user"))]
TherapistUser = Annotated[User, Depends(require_role("therapist"))]
DbSession = Annotated[Session, Depends(get_db)]
