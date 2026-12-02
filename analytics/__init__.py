"""Emotion statistics and time-based trend analysis."""

from analytics.emotion_trends import (
    EmotionRecord,
    build_trend_report,
    compare_periods,
    daily_trends,
    weekly_trends,
)
from analytics.statistics import (
    average_confidence,
    dominant_emotion,
    emotion_distribution,
    emotion_frequency,
    longest_streak,
    recurring_emotions,
)

__all__ = [
    "EmotionRecord",
    "average_confidence",
    "build_trend_report",
    "compare_periods",
    "daily_trends",
    "dominant_emotion",
    "emotion_distribution",
    "emotion_frequency",
    "longest_streak",
    "recurring_emotions",
    "weekly_trends",
]
