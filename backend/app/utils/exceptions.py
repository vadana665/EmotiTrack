"""Application errors and FastAPI exception handlers (no stack traces reach clients)."""

from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from ai.openai_service import LLMError, LLMRateLimitError
from emotion.classifier import ModelUnavailableError
from emotion.preprocessing import TextValidationError
from rag.vector_store import VectorStoreError
from triggers.embedder import EmbeddingUnavailableError

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "bad_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


def _error(status_code: int, code: str, message: str, **extra: object) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"success": False, "error": {"code": code, "message": message, **extra}})


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return _error(exc.status_code, exc.code, exc.message)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        response = _error(exc.status_code, f"http_{exc.status_code}", str(exc.detail))
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @app.exception_handler(TextValidationError)
    async def _text_error(_: Request, exc: TextValidationError) -> JSONResponse:
        return _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_text", str(exc))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Report field locations and messages, but never echo submitted values (may be private text).
        details = [{"field": ".".join(str(p) for p in e.get("loc", [])), "message": e.get("msg", "")} for e in exc.errors()]
        return _error(status.HTTP_422_UNPROCESSABLE_ENTITY, "validation_error", "Request validation failed.", details=details)

    @app.exception_handler(ModelUnavailableError)
    async def _model_error(_: Request, exc: ModelUnavailableError) -> JSONResponse:
        logger.error("Emotion model unavailable: %s", exc)
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, "model_unavailable", "The emotion model is unavailable.")

    @app.exception_handler(EmbeddingUnavailableError)
    async def _embedding_error(_: Request, exc: EmbeddingUnavailableError) -> JSONResponse:
        logger.error("Embedding model unavailable: %s", exc)
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, "embeddings_unavailable", "The embedding model is unavailable.")

    @app.exception_handler(VectorStoreError)
    async def _vector_error(_: Request, exc: VectorStoreError) -> JSONResponse:
        logger.error("Vector store error: %s", exc)
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, "vector_store_unavailable", "The knowledge base is unavailable.")

    @app.exception_handler(LLMError)
    async def _llm_error(_: Request, exc: LLMError) -> JSONResponse:
        code = status.HTTP_429_TOO_MANY_REQUESTS if isinstance(exc, LLMRateLimitError) else status.HTTP_503_SERVICE_UNAVAILABLE
        return _error(code, "ai_unavailable", str(exc))

    @app.exception_handler(SQLAlchemyError)
    async def _db_error(_: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("Database error: %s", type(exc).__name__)
        return _error(status.HTTP_500_INTERNAL_SERVER_ERROR, "database_error", "A database error occurred.")

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        error_id = uuid.uuid4().hex[:12]
        logger.exception("Unhandled error %s: %s", error_id, type(exc).__name__)
        return _error(status.HTTP_500_INTERNAL_SERVER_ERROR, "internal_error", "An unexpected error occurred.", error_id=error_id)
