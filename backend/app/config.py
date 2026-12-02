"""Application settings loaded from environment variables / ``.env``."""

from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, PrivateAttr, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import PROJECT_ROOT

logger = logging.getLogger(__name__)


def is_configured(value: str | None) -> bool:
    """False for empty values and ``your_...`` placeholders from ``.env.example``."""
    return bool(value) and not str(value).strip().lower().startswith("your_")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore", protected_namespaces=()
    )

    APP_NAME: str = "EmotiTrack"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    DEMO_MODE: bool = True

    DATABASE_URL: str = f"sqlite:///{(PROJECT_ROOT / 'emotitrack.db').as_posix()}"

    JWT_SECRET_KEY: SecretStr | None = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=5, le=60 * 24)

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Emotion model
    MODEL_NAME: str | None = None
    EMOTION_ACTIVATION: str = "auto"
    EMOTION_MAPPING_PATH: str | None = None
    MODEL_DEVICE: str | None = None
    PRELOAD_MODELS: bool = False

    # Trigger detection
    SENTENCE_MODEL_NAME: str | None = "sentence-transformers/all-MiniLM-L6-v2"
    TRIGGER_SIMILARITY_THRESHOLD: float = Field(default=0.70, gt=0.0, lt=1.0)
    TRIGGER_FALLBACK_SIMILARITY_THRESHOLD: float = Field(default=0.20, gt=0.0, lt=1.0)
    TRIGGER_MIN_CLUSTER_SIZE: int = Field(default=2, ge=2)
    TRIGGER_MAX_ENTRIES: int = Field(default=500, ge=2)

    # OpenAI
    OPENAI_API_KEY: SecretStr | None = None
    OPENAI_MODEL: str | None = None
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_TIMEOUT: float = 30.0
    OPENAI_MAX_RETRIES: int = 2

    # RAG / vector store
    VECTOR_STORE: str = "memory"  # memory | pinecone
    RAG_EMBEDDING_PROVIDER: str = "auto"  # auto | openai | sentence_transformers | tfidf
    RAG_TOP_K: int = 4
    PINECONE_API_KEY: SecretStr | None = None
    PINECONE_INDEX: str = "emotitrack"
    PINECONE_ENVIRONMENT: str | None = None  # legacy; unused by pinecone SDK v3+
    PINECONE_NAMESPACE: str = "knowledge-base"
    KNOWLEDGE_BASE_DIR: str = str(PROJECT_ROOT / "data" / "knowledge_base")
    CRISIS_RESOURCES_PATH: str = str(PROJECT_ROOT / "data" / "crisis_resources.json")

    _jwt_secret: str = PrivateAttr(default="")

    @field_validator("VECTOR_STORE")
    @classmethod
    def _vector_store(cls, value: str) -> str:
        value = value.lower()
        if value not in {"memory", "pinecone"}:
            raise ValueError("VECTOR_STORE must be 'memory' or 'pinecone'")
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def jwt_secret(self) -> str:
        return self._jwt_secret

    def model_post_init(self, __context: object) -> None:
        secret = self.JWT_SECRET_KEY.get_secret_value() if self.JWT_SECRET_KEY else ""
        if not is_configured(secret):
            if not self.DEMO_MODE:
                raise ValueError("JWT_SECRET_KEY must be set when DEMO_MODE is false.")
            secret = secrets.token_urlsafe(48)
            logger.warning("JWT_SECRET_KEY not set; generated an ephemeral key (tokens reset on restart).")
        elif len(secret) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters.")
        self._jwt_secret = secret

    def secret(self, name: str) -> str | None:
        """Return a SecretStr setting's value, or None if unset/placeholder."""
        value = getattr(self, name)
        raw = value.get_secret_value() if value is not None else None
        return raw if is_configured(raw) else None


@lru_cache
def get_settings() -> Settings:
    return Settings()


def project_path(*parts: str) -> Path:
    return PROJECT_ROOT.joinpath(*parts)
