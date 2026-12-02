"""Trend analytics (pure functions) and the combined /analysis endpoints."""

from datetime import datetime, timedelta, timezone

from analytics.emotion_trends import (
    EmotionRecord,
    build_trend_report,
    compare_periods,
    daily_trends,
    weekly_trends,
)
from analytics.statistics import (
    dominant_emotion,
    emotion_distribution,
    emotion_frequency,
    longest_streak,
    recurring_emotions,
)

NOW = datetime(2026, 9, 30, 12, 0, tzinfo=timezone.utc)


def _rec(i: int, emotion: str, days_ago: float, confidence: float = 0.8, demo: bool = False) -> EmotionRecord:
    return EmotionRecord(entry_id=i, emotion=emotion, confidence=confidence,
                         timestamp=NOW - timedelta(days=days_ago), is_demo=demo)


RECORDS = [
    _rec(1, "Joy", 13), _rec(2, "Joy", 12), _rec(3, "Trust", 10), _rec(4, "Joy", 9),
    _rec(5, "Fear", 5), _rec(6, "Fear", 4), _rec(7, "Sadness", 3), _rec(8, "Fear", 1, 0.6),
]


def test_frequency_and_dominant():
    freq = emotion_frequency(RECORDS)
    assert freq["Fear"] == 3 and freq["Joy"] == 3 and freq["Anger"] == 0
    assert dominant_emotion(RECORDS) in {"Fear", "Joy"}
    assert dominant_emotion([]) is None


def test_distribution_sums_to_one():
    dist = emotion_distribution(RECORDS)
    assert len(dist) == 8
    assert abs(sum(dist.values()) - 1.0) < 1e-6
    assert all(v == 0 for v in emotion_distribution([]).values())


def test_recurring_and_streak():
    recurring = {r["emotion"] for r in recurring_emotions(RECORDS, min_count=3)}
    assert recurring == {"Fear", "Joy"}
    streak = longest_streak(["Joy", "Fear", "Fear", "Sadness"])
    assert streak["emotion"] == "Fear" and streak["length"] == 2
    assert longest_streak([]) is None


def test_daily_and_weekly_buckets():
    daily = daily_trends(RECORDS)
    assert len(daily) == 8
    weekly = weekly_trends(RECORDS)
    assert sum(w["total"] for w in weekly) == len(RECORDS)
    assert all(datetime.fromisoformat(w["week_start"]).weekday() == 0 for w in weekly)


def test_compare_periods_detects_shift():
    change = compare_periods(RECORDS, window_days=7, now=NOW)
    assert change["current_period"]["entries"] == 4 and change["previous_period"]["entries"] == 4
    fear = next(c for c in change["changes"] if c["emotion"] == "Fear")
    joy = next(c for c in change["changes"] if c["emotion"] == "Joy")
    assert fear["delta"] > 0 and joy["delta"] < 0
    assert "Fear increased" in change["summary"]


def test_compare_periods_insufficient_data():
    change = compare_periods(RECORDS[:2], window_days=7, now=NOW)
    assert change["summary"].startswith("Not enough entries")


def test_trend_report_flags_demo_and_filters_range():
    records = RECORDS + [_rec(9, "Anger", 60, demo=True)]
    report = build_trend_report(records, days=30, now=NOW)
    assert report["total_entries"] == 8
    assert report["contains_demo_results"] is False
    assert report["recent_emotion"] == "Fear"
    assert len(report["timeline"]) == 8
    assert build_trend_report(records, days=None, now=NOW)["contains_demo_results"] is True


# ------------------------------------------------------------------ API tests

def test_analyze_endpoint_structure(client, auth_headers):
    r = client.post("/analysis/analyze", json={"text": "I feel nervous whenever I think about deadlines."},
                    headers=auth_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True
    assert body["emotion"]["primary"] == "Fear"
    assert body["demo"]["emotion"] is True          # demo predictor is labelled, never disguised
    assert body["summary"] and body["recommendations"]
    assert "trend" in body and "recent_change" in body["trend"]
    assert body["journal_entry_id"] is not None
    assert "not a diagnostic tool" in body["disclaimer"]


def test_analyze_without_saving(client, auth_headers):
    r = client.post("/analysis/analyze", json={"text": "A calm and happy afternoon.", "save": False},
                    headers=auth_headers)
    assert r.status_code == 200 and r.json()["journal_entry_id"] is None
    assert client.get("/journal", headers=auth_headers).json()["total"] == 0


def test_analyze_crisis_text_returns_safety_resources(client, auth_headers):
    r = client.post("/analysis/analyze", json={"text": "I don't want to live anymore.", "save": False},
                    headers=auth_headers)
    body = r.json()
    assert body["summary_source"] == "safety"
    assert body["safety"]["risk_level"] == "crisis"
    assert body["safety"]["resources"]


def test_analyze_rejects_empty_text(client, auth_headers):
    assert client.post("/analysis/analyze", json={"text": "   "}, headers=auth_headers).status_code == 422


def test_analyze_other_users_entry_is_404(client, auth_headers, other_headers):
    entry_id = client.post("/journal", json={"content": "Mine only."}, headers=auth_headers).json()["id"]
    r = client.post("/analysis/analyze", json={"journal_entry_id": entry_id}, headers=other_headers)
    assert r.status_code == 404
    assert r.json()["success"] is False


def test_emotion_endpoint(client, auth_headers):
    r = client.post("/analysis/emotion", json={"text": "I am so grateful and happy today!"}, headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["emotion"]["primary_emotion"] == "Joy"


def test_trends_endpoint(client, auth_headers):
    for text in ["I'm anxious about the exam.", "Worried about my exam results.", "Happy weekend with friends."]:
        client.post("/journal", json={"content": text}, headers=auth_headers)
    body = client.get("/analysis/trends?days=30", headers=auth_headers).json()
    assert body["success"] is True and body["total_entries"] == 3
    assert body["contains_demo_results"] is True
    assert set(body["distribution"]) >= {"Joy", "Fear", "Sadness"}


def test_trigger_endpoint(client, auth_headers):
    texts = [
        "Stressed about upcoming exams again.", "The exams make me anxious and stressed.",
        "Exams next week and I am stressed.", "Had a relaxing weekend with friends.",
    ]
    for text in texts:
        client.post("/journal", json={"content": text}, headers=auth_headers)
    r = client.post("/analysis/trigger", headers=auth_headers)
    assert r.status_code == 200, r.text
    clusters = r.json()["clusters"]
    assert any("exam" in c["trigger"] for c in clusters)
    stored = client.get("/analysis/triggers", headers=auth_headers).json()
    assert len(stored) == len(clusters)
    assert all("potential trigger" in c["description"].lower() for c in stored)
