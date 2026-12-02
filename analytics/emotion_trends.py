"""Daily/weekly emotion trends and period-over-period change detection."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable, Sequence

from analytics.statistics import (
    average_confidence,
    dominant_emotion,
    emotion_distribution,
    emotion_frequency,
    longest_streak,
    recurring_emotions,
)
from emotion.emotion_mapping import NEUTRAL_CATEGORY, PLUTCHIK_EMOTIONS


@dataclass(frozen=True)
class EmotionRecord:
    """One analysed journal entry."""

    entry_id: int
    emotion: str
    confidence: float
    timestamp: datetime
    is_demo: bool = False


def ensure_utc(value: datetime) -> datetime:
    """Treat naive datetimes (e.g. from SQLite) as UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _bucket_summary(records: Sequence[EmotionRecord]) -> dict[str, Any]:
    counts = emotion_frequency(records)
    return {
        "counts": counts,
        "neutral": sum(1 for r in records if r.emotion == NEUTRAL_CATEGORY),
        "total": len(records),
        "dominant": dominant_emotion(records),
        "average_confidence": round(sum(r.confidence for r in records) / len(records), 4) if records else None,
    }


def daily_trends(records: Iterable[EmotionRecord]) -> list[dict[str, Any]]:
    """Group records by calendar day (UTC)."""
    buckets: dict[date, list[EmotionRecord]] = defaultdict(list)
    for r in records:
        buckets[ensure_utc(r.timestamp).date()].append(r)
    return [{"date": day.isoformat(), **_bucket_summary(buckets[day])} for day in sorted(buckets)]


def weekly_trends(records: Iterable[EmotionRecord]) -> list[dict[str, Any]]:
    """Group records by ISO week; ``week_start`` is that week's Monday."""
    buckets: dict[date, list[EmotionRecord]] = defaultdict(list)
    for r in records:
        day = ensure_utc(r.timestamp).date()
        buckets[day - timedelta(days=day.weekday())].append(r)
    return [
        {"week_start": start.isoformat(), "iso_week": f"{start.isocalendar()[0]}-W{start.isocalendar()[1]:02d}",
         **_bucket_summary(buckets[start])}
        for start in sorted(buckets)
    ]


def compare_periods(
    records: Iterable[EmotionRecord],
    window_days: int = 7,
    now: datetime | None = None,
    min_delta: float = 0.10,
) -> dict[str, Any]:
    """Compare emotion shares in the latest window against the preceding window."""
    now = ensure_utc(now or datetime.now(timezone.utc))
    current_start = now - timedelta(days=window_days)
    previous_start = current_start - timedelta(days=window_days)
    items = list(records)
    current = [r for r in items if current_start < ensure_utc(r.timestamp) <= now]
    previous = [r for r in items if previous_start < ensure_utc(r.timestamp) <= current_start]
    current_dist = emotion_distribution(current)
    previous_dist = emotion_distribution(previous)

    changes = []
    for emotion in PLUTCHIK_EMOTIONS:
        delta = round(current_dist[emotion] - previous_dist[emotion], 4)
        changes.append({"emotion": emotion, "previous_share": previous_dist[emotion],
                        "current_share": current_dist[emotion], "delta": delta})
    changes.sort(key=lambda c: abs(c["delta"]), reverse=True)

    notable = [c for c in changes if abs(c["delta"]) >= min_delta]
    if not current or not previous:
        summary = f"Not enough entries in both of the last two {window_days}-day periods to compare trends."
    elif not notable:
        summary = f"Your emotional pattern over the last {window_days} days is similar to the {window_days} days before."
    else:
        parts = [
            f"{c['emotion']} {'increased' if c['delta'] > 0 else 'decreased'} from "
            f"{c['previous_share']:.0%} to {c['current_share']:.0%}"
            for c in notable[:3]
        ]
        summary = f"Compared with the previous {window_days} days: " + "; ".join(parts) + "."
    return {
        "window_days": window_days,
        "current_period": {"start": current_start.isoformat(), "end": now.isoformat(), "entries": len(current)},
        "previous_period": {"start": previous_start.isoformat(), "end": current_start.isoformat(), "entries": len(previous)},
        "changes": changes,
        "notable_changes": notable,
        "summary": summary,
    }


def build_trend_report(
    records: Iterable[EmotionRecord],
    days: int | None = 30,
    now: datetime | None = None,
    window_days: int = 7,
) -> dict[str, Any]:
    """Full trend report used by the dashboard and insights."""
    now = ensure_utc(now or datetime.now(timezone.utc))
    all_records = sorted(records, key=lambda r: ensure_utc(r.timestamp))
    in_range = [r for r in all_records if days is None or ensure_utc(r.timestamp) >= now - timedelta(days=days)]
    recent = in_range[-1] if in_range else None
    return {
        "period_days": days,
        "total_entries": len(in_range),
        "frequency": emotion_frequency(in_range),
        "neutral_entries": sum(1 for r in in_range if r.emotion == NEUTRAL_CATEGORY),
        "distribution": emotion_distribution(in_range),
        "dominant_emotion": dominant_emotion(in_range),
        "recent_emotion": recent.emotion if recent else None,
        "recent_confidence": recent.confidence if recent else None,
        "average_confidence": average_confidence(in_range),
        "recurring_emotions": recurring_emotions(in_range),
        "longest_streak": longest_streak([r.emotion for r in in_range]),
        "daily": daily_trends(in_range),
        "weekly": weekly_trends(in_range),
        "change": compare_periods(all_records, window_days=window_days, now=now),
        "timeline": [
            {"entry_id": r.entry_id, "timestamp": ensure_utc(r.timestamp).isoformat(),
             "emotion": r.emotion, "confidence": r.confidence, "is_demo": r.is_demo}
            for r in in_range
        ],
        "contains_demo_results": any(r.is_demo for r in in_range),
    }
