from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)
    use_journal_patterns: bool = Field(
        default=True, description="Include aggregated AI-derived patterns (never raw entries) in the prompt"
    )


class ChatResponseOut(BaseModel):
    success: bool = True
    reply: str
    mode: str
    sources: list[dict[str, Any]]
    safety: dict[str, Any]
    crisis_resources: list[dict[str, str]]
    notice: str
    disclaimer: str
