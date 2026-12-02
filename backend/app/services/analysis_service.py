"""Journal analysis pipeline: emotion -> themes -> trends -> RAG -> summary."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ai.openai_service import LLMError
from ai.safety import RiskLevel, check_input, check_output, crisis_response
from analytics.emotion_trends import EmotionRecord, build_trend_report
from app.config import get_settings
from app.models import EmotionAnalysis, JournalEntry, TriggerCluster, User
from app.services import journal_service
from app.services.ai_container import AIServices
from app.utils.time import ensure_utc, utcnow
from emotion.classifier import EmotionPrediction
from emotion.preprocessing import validate_text
from rag.chatbot import DISCLAIMER, unique_citations
from rag.prompts import build_summary_messages
from triggers.detector import TriggerDetectionResult, TriggerEntry

logger = logging.getLogger(__name__)

ANALYSIS_DISCLAIMER = (
    "Emotion labels and themes are AI predictions that may be incorrect. EmotiTrack is not a diagnostic tool, "
    "and these insights are informational, not medical advice."
)

# Knowledge-base query and fallback suggestions for each primary emotion.
EMOTION_GUIDANCE: dict[str, tuple[str, list[str]]] = {
    "Fear": ("managing stress worry and anxious feelings", [
        "Break the thing you're worried about into one small next step.",
        "Try a minute of slow breathing, making each out-breath a little longer.",
    ]),
    "Sadness": ("coping with sadness and reaching out for support", [
        "Consider reaching out to someone you trust today, even briefly.",
        "Be as kind to yourself as you would be to a friend feeling this way.",
    ]),
    "Anger": ("healthy coping with frustration and setting boundaries", [
        "Give yourself a short pause or some movement before responding.",
        "Write down what boundary felt crossed and what you'd like to happen next.",
    ]),
    "Disgust": ("noticing patterns and healthy coping strategies", [
        "Note what situation prompted the feeling and whether it recurs.",
        "Talk it through with someone you trust.",
    ]),
    "Surprise": ("understanding emotions and journaling reflection", [
        "Write a few lines about what was unexpected and how you responded.",
    ]),
    "Joy": ("noticing what lifts your mood and journaling", [
        "Note what contributed to this feeling so you can return to it.",
        "Share the moment with someone if you'd like to.",
    ]),
    "Trust": ("staying connected and healthy coping strategies", [
        "Notice the people and situations where you feel supported.",
    ]),
    "Anticipation": ("planning ahead and managing everyday stress", [
        "Plan one concrete step toward what you're looking forward to.",
    ]),
    "Neutral": ("journaling for self-reflection", [
        "Keep journaling regularly; patterns become clearer over a few weeks.",
    ]),
}
GENERAL_SUGGESTION = "If difficult feelings persist or feel serious, consider talking with a qualified mental-health professional."


# ---------------------------------------------------------------- emotion

def store_prediction(db: Session, entry: JournalEntry, prediction: EmotionPrediction) -> EmotionAnalysis:
    """Create or replace the analysis for an entry."""
    analysis = entry.analysis or EmotionAnalysis(journal_entry_id=entry.id)
    analysis.primary_emotion = prediction.primary_emotion
    analysis.source_emotion = prediction.source_label
    analysis.confidence = prediction.confidence
    analysis.all_emotions = prediction.all_emotions
    analysis.model_name = prediction.model_name
    analysis.is_demo = prediction.is_demo
    analysis.created_at = utcnow()
    if entry.analysis is None:
        db.add(analysis)
        entry.analysis = analysis
    db.commit()
    db.refresh(analysis)
    logger.info("Emotion analysis stored for entry %d (demo=%s)", entry.id, prediction.is_demo)
    return analysis


def classify_entry(db: Session, entry: JournalEntry, ai: AIServices) -> tuple[EmotionPrediction, EmotionAnalysis]:
    prediction = ai.classifier.classify(entry.content)
    return prediction, store_prediction(db, entry, prediction)


# ---------------------------------------------------------------- trends

def user_records(db: Session, user: User, since: datetime | None = None) -> list[EmotionRecord]:
    query = (
        select(JournalEntry.id, JournalEntry.created_at, EmotionAnalysis.primary_emotion,
               EmotionAnalysis.confidence, EmotionAnalysis.is_demo)
        .join(EmotionAnalysis, EmotionAnalysis.journal_entry_id == JournalEntry.id)
        .where(JournalEntry.user_id == user.id)
        .order_by(JournalEntry.created_at)
    )
    if since is not None:
        query = query.where(JournalEntry.created_at >= since)
    return [
        EmotionRecord(entry_id=row[0], timestamp=ensure_utc(row[1]), emotion=row[2], confidence=row[3], is_demo=row[4])
        for row in db.execute(query).all()
    ]


def trends(db: Session, user: User, days: int | None = 30) -> dict[str, Any]:
    return build_trend_report(user_records(db, user), days=days)


# ---------------------------------------------------------------- triggers

def detect_triggers(
    db: Session, user: User, ai: AIServices, since: datetime | None = None, until: datetime | None = None, persist: bool = True
) -> TriggerDetectionResult:
    """Cluster the user's most recent entries; replace stored clusters when ``persist``."""
    settings = get_settings()
    query = (
        select(JournalEntry).where(JournalEntry.user_id == user.id)
        .order_by(JournalEntry.created_at.desc()).limit(settings.TRIGGER_MAX_ENTRIES)
    )
    if since is not None:
        query = query.where(JournalEntry.created_at >= since)
    if until is not None:
        query = query.where(JournalEntry.created_at <= until)
    entries = list(reversed(db.scalars(query).all()))
    trigger_entries = [
        TriggerEntry(entry_id=e.id, text=e.content, emotion=e.analysis.primary_emotion if e.analysis else None)
        for e in entries
    ]
    result = ai.trigger_detector.detect(trigger_entries)
    if persist:
        db.execute(delete(TriggerCluster).where(TriggerCluster.user_id == user.id))
        for c in result.clusters:
            db.add(TriggerCluster(
                user_id=user.id, label=c.trigger, frequency=c.frequency, keywords=c.keywords, entry_ids=c.entry_ids,
                associated_emotions=c.associated_emotions, cohesion=c.cohesion, is_semantic=result.is_semantic,
            ))
        db.commit()
    return result


def stored_themes(db: Session, user: User) -> list[TriggerCluster]:
    return list(db.scalars(
        select(TriggerCluster).where(TriggerCluster.user_id == user.id).order_by(TriggerCluster.frequency.desc())
    ).all())


def user_pattern_context(db: Session, user: User) -> dict[str, Any]:
    """Aggregated, AI-derived patterns for chatbot personalisation (no raw text)."""
    report = trends(db, user, days=30)
    return {
        "dominant_emotion": report["dominant_emotion"],
        "recent_emotion": report["recent_emotion"],
        "themes": [t.label for t in stored_themes(db, user)],
        "trend_summary": report["change"]["summary"],
    }


# ---------------------------------------------------------------- summary

def _template_summary(prediction: EmotionPrediction, themes: list[str], trend_summary: str) -> str:
    qualifier = "In demo mode, the keyword heuristic suggests" if prediction.is_demo else "The model's prediction suggests"
    text = f"{qualifier} this entry mostly expresses {prediction.primary_emotion} ({prediction.confidence:.0%} confidence)."
    if themes:
        text += f" It shares a recurring theme with earlier entries: {', '.join(themes[:3])}."
    return f"{text} {trend_summary}"


def generate_summary(
    ai: AIServices, prediction: EmotionPrediction, themes: list[str], trend_summary: str
) -> tuple[str, list[str], str, list[dict[str, Any]]]:
    """Return (summary, recommendations, source, citations). The journal text is never sent to the LLM."""
    query, fallback_recs = EMOTION_GUIDANCE.get(prediction.primary_emotion, EMOTION_GUIDANCE["Neutral"])
    chunks = ai.retriever.retrieve(query, top_k=3)
    citations = unique_citations(chunks)
    if ai.llm.available:
        try:
            data = ai.llm.chat_json(build_summary_messages(
                prediction.primary_emotion, prediction.confidence, themes, trend_summary, chunks))
            summary = check_output(str(data.get("summary", ""))).text
            recs = [check_output(str(r)).text for r in data.get("recommendations", [])][:3]
            if summary and recs:
                return summary, recs + [GENERAL_SUGGESTION], "llm", citations
        except LLMError as exc:
            logger.warning("LLM summary unavailable, using template: %s", type(exc).__name__)
    recs = list(fallback_recs) + [f"Read more: {c['title']}" for c in citations[:1]] + [GENERAL_SUGGESTION]
    return _template_summary(prediction, themes, trend_summary), recs, "template", citations


# ---------------------------------------------------------------- full pipeline

def analyze(
    db: Session, user: User, ai: AIServices, text: str | None = None, entry_id: int | None = None,
    save: bool = True, title: str | None = None,
) -> dict[str, Any]:
    """Run the full pipeline for an existing entry or new text."""
    entry: JournalEntry | None
    if entry_id is not None:
        entry = journal_service.get_owned_entry(db, user, entry_id)
        content = entry.content
    else:
        content = validate_text(text)
        entry = journal_service.create_entry(db, user, content, title) if save else None

    safety = check_input(content)
    if entry is not None:
        prediction, _ = classify_entry(db, entry, ai)
        detection = detect_triggers(db, user, ai)
        themes_for_entry = [c for c in detection.clusters if entry.id in c.entry_ids]
    else:
        prediction = ai.classifier.classify(content)
        detection = None
        themes_for_entry = []

    report = trends(db, user, days=30)
    trend = {"recent_change": report["change"]["summary"], "dominant_emotion_30d": report["dominant_emotion"],
             "entries_30d": report["total_entries"]}
    theme_labels = [c.trigger for c in themes_for_entry]

    if safety.risk_level == RiskLevel.CRISIS:
        crisis = crisis_response(ai.crisis_resources)
        summary, recommendations, source, citations = crisis["message"], [
            "Contact local emergency services or a crisis line if you are in danger.",
            "Reach out to someone you trust and let them know how you're feeling.",
        ], "safety", []
        safety_info = safety.to_dict() | {"message": crisis["message"], "resources": crisis["resources"]}
    else:
        summary, recommendations, source, citations = generate_summary(ai, prediction, theme_labels, trend["recent_change"])
        safety_info = safety.to_dict() | {
            "resources": ai.crisis_resources if safety.risk_level == RiskLevel.ELEVATED else []}

    logger.info("Analysis completed (entry=%s, emotion=%s, themes=%d)", entry.id if entry else None,
                prediction.primary_emotion, len(theme_labels))
    return {
        "success": True,
        "journal_entry_id": entry.id if entry else None,
        "emotion": {"primary": prediction.primary_emotion, **prediction.to_dict()},
        "themes": theme_labels,
        "theme_details": [c.to_dict() for c in themes_for_entry],
        "trend": trend,
        "summary": summary,
        "summary_source": source,
        "recommendations": recommendations,
        "sources": citations,
        "safety": safety_info,
        "demo": {
            "emotion": prediction.is_demo,
            "themes": bool(detection and not detection.is_semantic),
            "summary": source == "template" and ai.demo_mode,
        },
        "disclaimer": f"{ANALYSIS_DISCLAIMER} {DISCLAIMER}",
    }


def period_bounds(start: Any, end: Any, default_days: int = 30) -> tuple[datetime, datetime]:
    """Convert optional dates to an inclusive UTC datetime range."""
    end_dt = datetime.combine(end, datetime.max.time(), tzinfo=timezone.utc) if end else utcnow()
    start_dt = (datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc) if start
                else end_dt - timedelta(days=default_days))
    return start_dt, end_dt
