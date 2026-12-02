"""Thin wrapper around the OpenAI Python SDK (v1+) with consistent error handling.

The API key is read from configuration on the server only; it is never sent to
the frontend and never logged.
"""

from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Base class for LLM failures."""


class LLMUnavailableError(LLMError):
    """No API key, SDK missing, authentication failure or service unreachable."""


class LLMRateLimitError(LLMError):
    """The provider rate-limited the request."""


class LLMTimeoutError(LLMError):
    """The request exceeded the configured timeout."""


class OpenAIService:
    """Chat completions and embeddings via OpenAI.

    Args:
        api_key: OpenAI key (``None``/placeholder disables the service).
        model: Chat model name.
        embedding_model: Embedding model name.
        timeout: Per-request timeout in seconds.
        max_retries: SDK-level automatic retries (covers transient 429/5xx).
    """

    def __init__(
        self,
        api_key: str | None,
        model: str | None,
        embedding_model: str = "text-embedding-3-small",
        timeout: float = 30.0,
        max_retries: int = 2,
        client: Any = None,
    ) -> None:
        self.model = model
        self.embedding_model = embedding_model
        self._client = client
        self._init_error: str | None = None
        if client is None:
            if not api_key or api_key.lower().startswith("your_") or not model or model.lower().startswith("your_"):
                self._init_error = "OPENAI_API_KEY or OPENAI_MODEL is not configured."
            else:
                try:
                    from openai import OpenAI

                    self._client = OpenAI(api_key=api_key, timeout=timeout, max_retries=max_retries)
                except ImportError:
                    self._init_error = "The openai package is not installed."
        if self._init_error:
            logger.info("OpenAI service disabled: %s", self._init_error)

    @property
    def available(self) -> bool:
        return self._client is not None

    def _require_client(self) -> Any:
        if self._client is None:
            raise LLMUnavailableError(self._init_error or "OpenAI client is not available.")
        return self._client

    def _translate(self, exc: Exception) -> LLMError:
        """Map SDK exceptions to our error types without leaking details."""
        name = type(exc).__name__
        logger.error("OpenAI request failed: %s", name)
        if name == "RateLimitError":
            return LLMRateLimitError("The AI service is rate-limited. Please try again shortly.")
        if name in {"APITimeoutError", "Timeout"}:
            return LLMTimeoutError("The AI service timed out.")
        if name in {"AuthenticationError", "PermissionDeniedError"}:
            return LLMUnavailableError("The AI service rejected the configured credentials.")
        return LLMUnavailableError("The AI service is currently unavailable.")

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.4, max_tokens: int = 600) -> str:
        """Return the assistant text for a list of chat messages."""
        client = self._require_client()
        try:
            response = client.chat.completions.create(
                model=self.model, messages=messages, temperature=temperature, max_tokens=max_tokens
            )
        except Exception as exc:  # noqa: BLE001 - translated below
            raise self._translate(exc) from exc
        content = response.choices[0].message.content or ""
        return content.strip()

    def chat_json(self, messages: list[dict[str, str]], temperature: float = 0.3, max_tokens: int = 700) -> dict[str, Any]:
        """Request a JSON object response (structured output) and parse it."""
        client = self._require_client()
        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )
        except Exception as exc:  # noqa: BLE001
            raise self._translate(exc) from exc
        raw = (response.choices[0].message.content or "").strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise LLMError("The AI service returned malformed JSON.") from exc
        if not isinstance(parsed, dict):
            raise LLMError("The AI service returned an unexpected JSON structure.")
        return parsed

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return embedding vectors for texts."""
        client = self._require_client()
        try:
            response = client.embeddings.create(model=self.embedding_model, input=texts)
        except Exception as exc:  # noqa: BLE001
            raise self._translate(exc) from exc
        return [item.embedding for item in response.data]
