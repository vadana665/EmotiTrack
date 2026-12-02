from __future__ import annotations


from app.utils.time import UTCDateTime
from pydantic import BaseModel, ConfigDict, Field, field_validator

from emotion.preprocessing import MAX_TEXT_LENGTH


class JournalCreate(BaseModel):
    content: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH)
    title: str | None = Field(default=None, max_length=200)
    analyze: bool = Field(default=True, description="Run emotion analysis immediately after saving")

    @field_validator("content")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("Journal entry must contain at least 3 non-space characters.")
        return value.strip()


class EmotionAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    primary_emotion: str
    source_emotion: str
    confidence: float
    all_emotions: list[dict]
    model_name: str
    is_demo: bool
    created_at: UTCDateTime


class JournalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str | None
    content: str
    created_at: UTCDateTime
    analysis: EmotionAnalysisOut | None = None


class JournalList(BaseModel):
    items: list[JournalOut]
    total: int
