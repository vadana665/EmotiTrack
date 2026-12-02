"""Privacy-aware insight generation and explicit sharing with therapists.

Privacy model: everything is private by default. A therapist can only read a
``SharedInsight`` that the owner explicitly created for them (with
``confirm=true``). Raw journal text is included only for entries the owner
individually selected.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from analytics.emotion_trends import build_trend_report
from app.models import JournalEntry, SharedInsight, User
from app.schemas.sharing import ShareRequest, SharedInsightOut
from app.services import analysis_service
from app.services.ai_container import AIServices
from app.utils.exceptions import AppError, NotFoundError
from app.utils.time import ensure_utc, utcnow

logger = logging.getLogger(__name__)

AI_LABEL = "AI-generated insight: predictions may be incorrect and are not a diagnosis."


def _period_report(db: Session, user: User, start: datetime, end: datetime) -> dict[str, Any]:
    records = [r for r in analysis_service.user_records(db, user, since=start) if r.timestamp <= end]
    days = max(1, (end - start).days)
    return build_trend_report(records, days=days, now=end)


def _trend_section(report: dict[str, Any]) -> dict[str, Any]:
    ranked = sorted(((e, s) for e, s in report["distribution"].items() if s > 0), key=lambda x: -x[1])
    return {
        "dominant_emotion": report["dominant_emotion"],
        "top_emotions": [{"emotion": e, "share": s} for e, s in ranked[:3]],
        "distribution": report["distribution"],
        "total_entries": report["total_entries"],
        "change_summary": report["change"]["summary"],
        "contains_demo_results": report["contains_demo_results"],
    }


def _weekly_section(report: dict[str, Any]) -> dict[str, Any]:
    weeks = [{"week_start": w["week_start"], "entries": w["total"], "dominant": w["dominant"]} for w in report["weekly"]]
    if report["total_entries"]:
        text = (f"Across {report['total_entries']} analysed entries, the most frequent predicted emotion was "
                f"{report['dominant_emotion'] or 'Neutral'}. {report['change']['summary']}")
    else:
        text = "No analysed entries in this period."
    return {"weeks": weeks, "summary": text, "contains_demo_results": report["contains_demo_results"]}


def _theme_section(result: Any) -> dict[str, Any]:
    return {
        "themes": [{"theme": c.trigger, "frequency": c.frequency, "associated_emotions": c.associated_emotions,
                    "keywords": c.keywords} for c in result.clusters],
        "method": "semantic embeddings" if result.is_semantic else "lexical TF-IDF (demo fallback)",
        "note": "Recurring text themes / potential triggers, not clinically validated causes.",
    }


def build_candidates(db: Session, user: User, ai: AIServices, start: datetime, end: datetime) -> dict[str, Any]:
    """Preview what could be shared. Nothing is shared by calling this."""
    report = _period_report(db, user, start, end)
    themes = analysis_service.detect_triggers(db, user, ai, since=start, until=end, persist=False)
    entries = db.scalars(
        select(JournalEntry).where(JournalEntry.user_id == user.id, JournalEntry.created_at >= start,
                                   JournalEntry.created_at <= end).order_by(JournalEntry.created_at.desc())
    ).all()
    return {
        "period_start": start.date(),
        "period_end": end.date(),
        "candidates": [
            {"type": "emotion_trends", "title": "Emotion trends", "source": "ai_generated", "preview": _trend_section(report)},
            {"type": "recurring_themes", "title": "Recurring themes", "source": "ai_generated", "preview": _theme_section(themes)},
            {"type": "weekly_summary", "title": "Weekly summary", "source": "ai_generated", "preview": _weekly_section(report)},
        ],
        # Only ids, dates and titles are listed; the owner picks entries explicitly.
        "shareable_entries": [
            {"id": e.id, "title": e.title, "created_at": ensure_utc(e.created_at).isoformat(),
             "primary_emotion": e.analysis.primary_emotion if e.analysis else None}
            for e in entries
        ],
    }


def share(db: Session, user: User, ai: AIServices, request: ShareRequest) -> SharedInsight:
    if not request.confirm:
        raise AppError("Sharing requires explicit confirmation (confirm=true).")
    therapist = db.scalar(select(User).where(User.username == request.therapist_username))
    if therapist is None or therapist.role != "therapist" or not therapist.is_active:
        raise NotFoundError("No therapist account with that username.")
    if therapist.id == user.id:
        raise AppError("You cannot share insights with yourself.")

    start, end = analysis_service.period_bounds(request.period_start, request.period_end)
    report = _period_report(db, user, start, end)
    sections: list[dict[str, Any]] = []
    if "emotion_trends" in request.insight_types:
        sections.append({"type": "emotion_trends", "title": "Emotion trends", "source": "ai_generated",
                         "label": AI_LABEL, "data": _trend_section(report)})
    if "recurring_themes" in request.insight_types:
        themes = analysis_service.detect_triggers(db, user, ai, since=start, until=end, persist=False)
        sections.append({"type": "recurring_themes", "title": "Recurring themes", "source": "ai_generated",
                         "label": AI_LABEL, "data": _theme_section(themes)})
    if "weekly_summary" in request.insight_types:
        sections.append({"type": "weekly_summary", "title": "Weekly summary", "source": "ai_generated",
                         "label": AI_LABEL, "data": _weekly_section(report)})
    if "journal_entry" in request.insight_types:
        entries = db.scalars(
            select(JournalEntry).where(JournalEntry.user_id == user.id, JournalEntry.id.in_(request.journal_entry_ids))
        ).all()
        if len(entries) != len(set(request.journal_entry_ids)):
            raise NotFoundError("One or more selected journal entries were not found.")
        for e in sorted(entries, key=lambda x: x.created_at):
            sections.append({"type": "journal_entry", "title": e.title or "Journal entry", "source": "user_written",
                             "label": "User-written content, shared by the user.",
                             "data": {"entry_id": e.id, "date": ensure_utc(e.created_at).date().isoformat(),
                                      "content": e.content}})
    if request.user_note:
        sections.append({"type": "user_note", "title": "Note from the user", "source": "user_written",
                         "label": "User-written content, shared by the user.", "data": {"text": request.user_note}})

    now = utcnow()
    insight = SharedInsight(
        user_id=user.id, therapist_id=therapist.id,
        title=request.title or f"Insights {start.date().isoformat()} to {end.date().isoformat()}",
        content=sections, insight_types=list(request.insight_types), period_start=start, period_end=end,
        created_at=now, shared_at=now,
    )
    db.add(insight)
    db.commit()
    db.refresh(insight)
    logger.info("User %d shared insight %d (%s) with therapist %d", user.id, insight.id, request.insight_types, therapist.id)
    return insight


def to_out(insight: SharedInsight) -> SharedInsightOut:
    return SharedInsightOut(
        id=insight.id, title=insight.title, owner_username=insight.owner.username,
        therapist_username=insight.therapist.username, insight_types=insight.insight_types,
        period_start=ensure_utc(insight.period_start), period_end=ensure_utc(insight.period_end),
        content=insight.content, revoked=insight.revoked, created_at=ensure_utc(insight.created_at),
        shared_at=ensure_utc(insight.shared_at),
    )


def list_for(db: Session, user: User) -> list[SharedInsight]:
    """Therapists see active insights shared with them; users see what they shared."""
    if user.role == "therapist":
        query = select(SharedInsight).where(SharedInsight.therapist_id == user.id, SharedInsight.revoked.is_(False))
    else:
        query = select(SharedInsight).where(SharedInsight.user_id == user.id)
    return list(db.scalars(query.order_by(SharedInsight.shared_at.desc())).all())


def get_visible(db: Session, user: User, insight_id: int) -> SharedInsight:
    insight = db.get(SharedInsight, insight_id)
    visible = insight is not None and (
        insight.user_id == user.id or (insight.therapist_id == user.id and not insight.revoked)
    )
    if not visible:
        raise NotFoundError("Shared insight not found.")
    return insight  # type: ignore[return-value]


def revoke(db: Session, user: User, insight_id: int) -> SharedInsight:
    insight = db.get(SharedInsight, insight_id)
    if insight is None or insight.user_id != user.id:
        raise NotFoundError("Shared insight not found.")
    insight.revoked = True
    db.commit()
    db.refresh(insight)
    logger.info("User %d revoked shared insight %d", user.id, insight_id)
    return insight
