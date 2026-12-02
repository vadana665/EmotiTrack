"""Chat orchestration: personalised (aggregated) context + RAG chatbot."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import User
from app.schemas.chat import ChatRequest
from app.services import analysis_service
from app.services.ai_container import AIServices


def chat(db: Session, user: User, ai: AIServices, request: ChatRequest) -> dict[str, Any]:
    context = analysis_service.user_pattern_context(db, user) if request.use_journal_patterns else None
    history = [turn.model_dump() for turn in request.history]
    response = ai.chatbot.respond(request.message, user_context=context, history=history)
    return {"success": True, **response.to_dict()}
