"""Aggregate statistics over emotion records.

All functions accept any iterable of objects with ``emotion`` and ``confidence``
attributes (see :class:`analytics.emotion_trends.EmotionRecord`).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Iterable, Protocol

from emotion.emotion_mapping import PLUTCHIK_EMOTIONS


class HasEmotion(Protocol):
    emotion: str
    confidence: float


def emotion_frequency(records: Iterable[HasEmotion], include_all: bool = True) -> dict[str, int]:
    """Count records per emotion. With ``include_all`` every Plutchik emotion appears (possibly 0)."""
    counts = Counter(r.emotion for r in records)
    if include_all:
        base = {emotion: 0 for emotion in PLUTCHIK_EMOTIONS}
        base.update(counts)
        return base
    return dict(counts)


def emotion_distribution(records: Iterable[HasEmotion], plutchik_only: bool = True) -> dict[str, float]:
    """Return each emotion's share of records (0-1). Neutral is excluded when ``plutchik_only``."""
    items = [r for r in records if not plutchik_only or r.emotion in PLUTCHIK_EMOTIONS]
    total = len(items)
    counts = Counter(r.emotion for r in items)
    keys = PLUTCHIK_EMOTIONS if plutchik_only else tuple(counts)
    return {k: round(counts.get(k, 0) / total, 4) if total else 0.0 for k in keys}


def dominant_emotion(records: Iterable[HasEmotion]) -> str | None:
    """Most frequent Plutchik emotion; ties broken by higher mean confidence."""
    items = [r for r in records if r.emotion in PLUTCHIK_EMOTIONS]
    if not items:
        return None
    counts = Counter(r.emotion for r in items)
    confidence = average_confidence(items)
    return max(counts, key=lambda e: (counts[e], confidence.get(e, 0.0)))


def average_confidence(records: Iterable[HasEmotion]) -> dict[str, float]:
    """Mean model confidence per emotion."""
    sums: dict[str, list[float]] = defaultdict(list)
    for r in records:
        sums[r.emotion].append(float(r.confidence))
    return {e: round(sum(v) / len(v), 4) for e, v in sums.items()}


def recurring_emotions(records: Iterable[HasEmotion], min_count: int = 3, min_share: float = 0.2) -> list[dict]:
    """Emotions that recur often enough to be worth highlighting."""
    items = [r for r in records if r.emotion in PLUTCHIK_EMOTIONS]
    total = len(items)
    if not total:
        return []
    counts = Counter(r.emotion for r in items)
    return [
        {"emotion": e, "count": c, "share": round(c / total, 4)}
        for e, c in counts.most_common()
        if c >= min_count and c / total >= min_share
    ]


def longest_streak(ordered_emotions: list[str]) -> dict | None:
    """Longest run of consecutive entries with the same emotion (input in time order)."""
    if not ordered_emotions:
        return None
    best_emotion, best_len = ordered_emotions[0], 1
    current_emotion, current_len = ordered_emotions[0], 1
    for emotion in ordered_emotions[1:]:
        if emotion == current_emotion:
            current_len += 1
        else:
            current_emotion, current_len = emotion, 1
        if current_len > best_len:
            best_emotion, best_len = current_emotion, current_len
    return {"emotion": best_emotion, "length": best_len}
