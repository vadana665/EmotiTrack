"""Prompt templates. All prompts forbid diagnosis and therapist impersonation."""

from __future__ import annotations

from typing import Any, Sequence

from rag.retriever import RetrievedChunk

SYSTEM_PROMPT = """You are EmotiTrack's journaling companion, an AI assistant inside a self-reflection app.

Rules you must always follow:
- You are an AI, not a therapist, counsellor, psychologist or doctor. Never claim or imply otherwise.
- Never diagnose, name, or suggest that the user has a mental-health condition, even if asked. Explain that only a qualified professional can assess that.
- Never give medication, dosage or treatment instructions.
- Ground factual statements in the CONTEXT passages. If the context does not cover the question, say so briefly and keep advice general.
- Emotion labels and themes in USER PATTERNS are AI predictions that may be wrong; describe them tentatively ("your entries suggest...").
- Be warm, concise (under 180 words), and practical. Suggest talking to a qualified professional when concerns persist or feel serious.
- If the user mentions danger to themselves or others, encourage them to contact emergency services or a crisis line immediately.
"""

SUMMARY_SYSTEM_PROMPT = """You write short, supportive reflections for a journaling app.
You are not a therapist and must not diagnose, label conditions, or give medical advice.
Emotion labels are AI predictions and may be wrong; phrase them tentatively.
Ground any recommendation in the CONTEXT passages.
Respond ONLY with a JSON object: {"summary": string (max 70 words), "recommendations": [2-3 short strings]}."""


def format_context(chunks: Sequence[RetrievedChunk]) -> str:
    if not chunks:
        return "(no relevant passages found)"
    return "\n\n".join(f"[{i + 1}] {c.title} (source: {c.source})\n{c.text}" for i, c in enumerate(chunks))


def format_user_patterns(user_context: dict[str, Any] | None) -> str:
    """Only aggregated, AI-derived patterns are included - never raw journal text."""
    if not user_context:
        return "(no journal patterns available)"
    lines = []
    if user_context.get("dominant_emotion"):
        lines.append(f"Most frequent predicted emotion (last 30 days): {user_context['dominant_emotion']}")
    if user_context.get("recent_emotion"):
        lines.append(f"Most recent predicted emotion: {user_context['recent_emotion']}")
    if user_context.get("themes"):
        lines.append("Recurring text themes: " + ", ".join(user_context["themes"][:5]))
    if user_context.get("trend_summary"):
        lines.append(f"Trend: {user_context['trend_summary']}")
    return "\n".join(lines) or "(no journal patterns available)"


def build_chat_messages(
    question: str,
    chunks: Sequence[RetrievedChunk],
    user_context: dict[str, Any] | None = None,
    history: Sequence[dict[str, str]] | None = None,
    diagnosis_request: bool = False,
) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in (history or [])[-6:]:
        if turn.get("role") in {"user", "assistant"} and turn.get("content"):
            messages.append({"role": turn["role"], "content": str(turn["content"])[:2000]})
    reminder = (
        "\nNOTE: The user is asking for a diagnosis. Kindly explain you cannot diagnose and suggest a qualified professional."
        if diagnosis_request else ""
    )
    messages.append({
        "role": "user",
        "content": (
            f"CONTEXT:\n{format_context(chunks)}\n\nUSER PATTERNS:\n{format_user_patterns(user_context)}"
            f"{reminder}\n\nQUESTION:\n{question}"
        ),
    })
    return messages


def build_summary_messages(
    emotion: str,
    confidence: float,
    themes: Sequence[str],
    trend_summary: str,
    chunks: Sequence[RetrievedChunk],
) -> list[dict[str, str]]:
    """The journal text itself is not sent; only the derived analysis."""
    return [
        {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
        {"role": "user", "content": (
            f"Predicted primary emotion: {emotion} (confidence {confidence:.2f})\n"
            f"Recurring themes this entry belongs to: {', '.join(themes) or 'none'}\n"
            f"Trend: {trend_summary}\n\nCONTEXT:\n{format_context(chunks)}"
        )},
    ]
