"""RAG chatbot with safety checks before and after the LLM call.

Flow: input safety -> retrieval -> prompt -> LLM -> output safety -> response.
Without an LLM (demo mode or outage) the bot returns an extractive answer built
only from retrieved passages, clearly labelled as such.
"""

from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

from ai.openai_service import LLMError, OpenAIService
from ai.safety import check_input, check_output, crisis_response
from rag.prompts import build_chat_messages
from rag.retriever import RetrievedChunk, Retriever

logger = logging.getLogger(__name__)

DISCLAIMER = (
    "EmotiTrack's assistant is an AI, not a therapist. Its responses are informational, may contain errors, "
    "and are not medical advice. If you are in crisis, contact emergency services or a crisis line."
)


@dataclass
class ChatResponse:
    reply: str
    mode: str  # "llm" | "retrieval_only" | "safety"
    sources: list[dict[str, Any]] = field(default_factory=list)
    safety: dict[str, Any] = field(default_factory=dict)
    crisis_resources: list[dict[str, str]] = field(default_factory=list)
    notice: str = ""
    disclaimer: str = DISCLAIMER

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _first_sentences(text: str, count: int = 2) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    return " ".join(s for s in sentences[:count] if s)


def unique_citations(chunks: Sequence[RetrievedChunk]) -> list[dict[str, Any]]:
    """One citation per source document, keeping the best score."""
    seen: dict[str, dict[str, Any]] = {}
    for chunk in chunks:
        if chunk.title not in seen:
            seen[chunk.title] = chunk.citation()
    return list(seen.values())


class Chatbot:
    def __init__(self, retriever: Retriever, llm: OpenAIService | None, crisis_resources: list[dict[str, str]] | None = None) -> None:
        self.retriever = retriever
        self.llm = llm
        self.crisis_resources = crisis_resources or []

    def _extractive_reply(self, chunks: Sequence[RetrievedChunk]) -> str:
        if not chunks:
            return (
                "I couldn't find anything in my knowledge base about that. I can share general information on "
                "emotions, journaling, stress, sleep, mindfulness and when to seek professional support."
            )
        points, titles = [], set()
        for c in chunks:
            if c.title in titles:
                continue
            titles.add(c.title)
            points.append(f"- {c.title}: {_first_sentences(c.text)}")
            if len(points) == 3:
                break
        return "Here is what my knowledge base says that may be relevant:\n" + "\n".join(points)

    def respond(
        self,
        message: str,
        user_context: dict[str, Any] | None = None,
        history: Sequence[dict[str, str]] | None = None,
    ) -> ChatResponse:
        assessment = check_input(message)
        if assessment.block_llm:
            crisis = crisis_response(self.crisis_resources)
            return ChatResponse(reply=crisis["message"], mode="safety", safety=assessment.to_dict(),
                                crisis_resources=crisis["resources"])

        chunks = self.retriever.retrieve(message)
        sources = unique_citations(chunks)

        if self.llm is None or not self.llm.available:
            return ChatResponse(
                reply=self._extractive_reply(chunks), mode="retrieval_only", sources=sources,
                safety=assessment.to_dict(),
                notice="Demo Mode: no language model is configured, so this reply quotes the retrieved knowledge-base passages directly.",
            )

        messages = build_chat_messages(message, chunks, user_context, history,
                                       diagnosis_request="diagnosis_request" in assessment.categories)
        try:
            raw = self.llm.chat(messages)
        except LLMError as exc:
            logger.warning("LLM unavailable for chat, falling back to retrieval-only: %s", type(exc).__name__)
            return ChatResponse(
                reply=self._extractive_reply(chunks), mode="retrieval_only", sources=sources,
                safety=assessment.to_dict(),
                notice=f"The AI service is unavailable ({exc}). Showing retrieved passages instead.",
            )
        checked = check_output(raw)
        safety = assessment.to_dict() | {"output_issues": checked.issues}
        return ChatResponse(reply=checked.text, mode="llm", sources=sources, safety=safety,
                            crisis_resources=self.crisis_resources if assessment.risk_level.value != "none" else [])
