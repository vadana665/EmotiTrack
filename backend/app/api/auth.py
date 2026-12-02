from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select

from app.auth.dependencies import CurrentUser, DbSession, get_token_payload
from app.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.auth.security import create_access_token, hash_password, verify_password
from app.models import RevokedToken, User
from app.utils.exceptions import ConflictError

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession) -> User:
    existing = db.scalar(select(User).where(or_(User.username == payload.username, User.email == payload.email.lower())))
    if existing is not None:
        raise ConflictError("Username or email is already registered.")
    user = User(username=payload.username, email=payload.email.lower(), password_hash=hash_password(payload.password),
                role=payload.role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    identifier = payload.username.strip()
    user = db.scalar(select(User).where(or_(User.username == identifier, User.email == identifier.lower())))
    # Same error for unknown user and wrong password to avoid account enumeration.
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password.")
    token, expires = create_access_token(user.id, user.role)
    return TokenResponse(access_token=token, expires_at=expires, user=UserOut.model_validate(user))


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(db: DbSession, payload: dict = Depends(get_token_payload)) -> dict:
    """Revoke the current token (stateless JWTs are denylisted by ``jti`` until expiry)."""
    db.add(RevokedToken(jti=payload["jti"], expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc)))
    db.commit()
    return {"success": True, "message": "Logged out."}


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
