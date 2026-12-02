"""Fake OpenAIService (no network, no keys)."""

from __future__ import annotations

from typing import Any

from ai.openai_service import LLMUnavailableError


class FakeLLM:
    """Stands in for OpenAIService. Records calls; returns scripted text."""

    model = "fake-llm"
    embedding_model = "fake-embeddings"

    def __init__(self, reply: str = "Journaling regularly can help you notice patterns.", available: bool = True,
                 error: Exception | None = None) -> None:
        self.reply = reply
        self._available = available
        self.error = error
        self.calls: list[list[dict[str, str]]] = []

    @property
    def available(self) -> bool:
        return self._available

    def chat(self, messages: list[dict[str, str]], **_: Any) -> str:
        self.calls.append(messages)
        if self.error:
            raise self.error
        return self.reply

    def chat_json(self, messages: list[dict[str, str]], **_: Any) -> dict[str, Any]:
        self.calls.append(messages)
        if self.error:
            raise self.error
        return {"summary": self.reply, "recommendations": ["Take a short walk.", "Write down one small next step."]}

    def embed(self, texts: list[str]) -> list[list[float]]:
        raise LLMUnavailableError("embeddings not faked")
