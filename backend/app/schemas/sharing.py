from __future__ import annotations

from datetime import date
from typing import Any, Literal

from app.utils.time import UTCDateTime
from pydantic import BaseModel, Field, model_validator

InsightType = Literal["emotion_trends", "recurring_themes", "weekly_summary", "journal_entry"]


class InsightCandidate(BaseModel):
    type: InsightType
    title: str
    source: Literal["ai_generated", "user_written"]
    preview: dict[str, Any]


class InsightsResponse(BaseModel):
    period_start: date
    period_end: date
    candidates: list[InsightCandidate]
    shareable_entries: list[dict[str, Any]]


class ShareRequest(BaseModel):
    therapist_username: str = Field(min_length=3, max_length=50)
    insight_types: list[InsightType] = Field(min_length=1)
    period_start: date | None = None
    period_end: date | None = None
    journal_entry_ids: list[int] = Field(default_factory=list, max_length=20)
    user_note: str | None = Field(default=None, max_length=2000)
    title: str | None = Field(default=None, max_length=200)
    confirm: bool = Field(description="Must be true: the user explicitly confirms sharing")

    @model_validator(mode="after")
    def _check(self) -> "ShareRequest":
        if "journal_entry" in self.insight_types and not self.journal_entry_ids:
            raise ValueError("Select at least one journal entry to share, or remove 'journal_entry'.")
        if self.journal_entry_ids and "journal_entry" not in self.insight_types:
            raise ValueError("journal_entry_ids were provided but 'journal_entry' was not selected.")
        if self.period_start and self.period_end and self.period_start > self.period_end:
            raise ValueError("period_start must be on or before period_end.")
        return self


class SharedInsightOut(BaseModel):
    id: int
    title: str
    owner_username: str
    therapist_username: str
    insight_types: list[str]
    period_start: UTCDateTime | None
    period_end: UTCDateTime | None
    content: list[dict[str, Any]]
    revoked: bool
    created_at: UTCDateTime
    shared_at: UTCDateTime
