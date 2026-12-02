from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator

from emotion.preprocessing import MAX_TEXT_LENGTH


class EmotionRequest(BaseModel):
    """Provide either raw ``text`` (not stored) or an owned ``journal_entry_id`` (result stored)."""

    text: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    journal_entry_id: int | None = None

    @model_validator(mode="after")
    def _one_source(self) -> "EmotionRequest":
        if (self.text is None) == (self.journal_entry_id is None):
            raise ValueError("Provide exactly one of 'text' or 'journal_entry_id'.")
        return self


class AnalyzeRequest(EmotionRequest):
    save: bool = Field(default=True, description="When sending text, save it as a new journal entry")
    title: str | None = Field(default=None, max_length=200)


class EmotionScore(BaseModel):
    emotion: str
    confidence: float


class EmotionResult(BaseModel):
    primary_emotion: str
    confidence: float
    source_label: str
    all_emotions: list[EmotionScore]
    source_labels: list[dict[str, Any]]
    model_name: str
    mode: str
    is_demo: bool
    notice: str


class EmotionResponse(BaseModel):
    success: bool = True
    journal_entry_id: int | None = None
    emotion: EmotionResult


class TriggerClusterOut(BaseModel):
    trigger: str
    keywords: list[str]
    frequency: int
    entry_ids: list[int]
    associated_emotions: list[str]
    cohesion: float
    description: str


class TriggerResponse(BaseModel):
    success: bool = True
    clusters: list[TriggerClusterOut]
    entries_analyzed: int
    similarity_threshold: float
    embedder: str
    is_semantic: bool
    notice: str


class AnalyzeResponse(BaseModel):
    success: bool = True
    journal_entry_id: int | None
    emotion: dict[str, Any]
    themes: list[str]
    theme_details: list[TriggerClusterOut]
    trend: dict[str, Any]
    summary: str
    summary_source: str
    recommendations: list[str]
    sources: list[dict[str, Any]]
    safety: dict[str, Any]
    demo: dict[str, bool]
    disclaimer: str
