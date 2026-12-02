"""Emotion classification, preprocessing and Plutchik mapping (models mocked)."""

import json

import numpy as np
import pytest

from emotion.classifier import (
    DemoPredictor,
    EmotionClassifier,
    ModelUnavailableError,
    TransformersPredictor,
    build_classifier,
)
from emotion.emotion_mapping import (
    DEFAULT_PLUTCHIK_MAPPING,
    GOEMOTIONS_LABELS,
    NEUTRAL_CATEGORY,
    PLUTCHIK_EMOTIONS,
    aggregate_to_plutchik,
    load_mapping,
    map_to_plutchik,
)
from emotion.preprocessing import TextValidationError, preprocess_text


def test_mapping_covers_all_goemotions_labels():
    assert len(GOEMOTIONS_LABELS) == 28
    assert set(DEFAULT_PLUTCHIK_MAPPING) == set(GOEMOTIONS_LABELS)
    assert set(DEFAULT_PLUTCHIK_MAPPING.values()) == set(PLUTCHIK_EMOTIONS) | {NEUTRAL_CATEGORY}


def test_specific_mappings():
    assert map_to_plutchik("disappointment") == "Sadness"
    assert map_to_plutchik("nervousness") == "Fear"
    assert map_to_plutchik("admiration") == "Trust"
    assert map_to_plutchik("curiosity") == "Anticipation"
    assert map_to_plutchik("annoyance") == "Anger"
    assert map_to_plutchik("neutral") == NEUTRAL_CATEGORY
    assert map_to_plutchik("not-a-label") is None


def test_mapping_override(tmp_path):
    path = tmp_path / "mapping.json"
    path.write_text(json.dumps({"love": "Joy"}))
    mapping = load_mapping(path)
    assert mapping["love"] == "Joy" and mapping["anger"] == "Anger"
    path.write_text(json.dumps({"love": "Happiness"}))
    with pytest.raises(ValueError):
        load_mapping(path)


def test_aggregate_uses_max_per_category():
    scores = aggregate_to_plutchik({"anger": 0.4, "annoyance": 0.7, "joy": 0.2, "unknown": 0.9})
    assert scores == {"Anger": 0.7, "Joy": 0.2}


def test_preprocessing():
    assert preprocess_text("  Hello   world  ") == "Hello world"
    assert "[URL]" in preprocess_text("see https://example.com now")
    assert "[EMAIL]" in preprocess_text("mail me at a@b.com please")
    with pytest.raises(TextValidationError):
        preprocess_text("   ")
    with pytest.raises(TextValidationError):
        preprocess_text("x" * 10_001)


def test_classifier_with_mocked_predictor():
    def predictor(_: str) -> dict:
        return {"disappointment": 0.91, "fear": 0.04, "neutral": 0.05}

    result = EmotionClassifier(predictor, is_demo=False).classify("I failed my test.")
    assert result.primary_emotion == "Sadness"
    assert result.source_label == "disappointment"
    assert result.confidence == pytest.approx(0.91)
    assert result.all_emotions[0] == {"emotion": "Sadness", "confidence": 0.91}
    assert result.is_demo is False and result.mode == "model"


def test_neutral_primary():
    result = EmotionClassifier(lambda _: {"neutral": 0.8, "joy": 0.1}, is_demo=False).classify("The bus came.")
    assert result.primary_emotion == NEUTRAL_CATEGORY


class _FakeTensor:
    def __init__(self, values):
        self._values = np.asarray(values, dtype=np.float32)

    def detach(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return self._values


class _FakeConfig:
    id2label = {i: label for i, label in enumerate(GOEMOTIONS_LABELS)}
    problem_type = "multi_label_classification"


class _FakeModel:
    config = _FakeConfig()

    def __call__(self, **_):
        logits = [-5.0] * len(GOEMOTIONS_LABELS)
        logits[GOEMOTIONS_LABELS.index("nervousness")] = 3.0
        return type("Out", (), {"logits": _FakeTensor([logits])})()


def test_transformers_predictor_with_mocked_model():
    predictor = TransformersPredictor("fake/bert", tokenizer=lambda *a, **k: {"input_ids": [[1, 2]]}, model=_FakeModel())
    assert predictor.activation == "sigmoid"
    result = EmotionClassifier(predictor, is_demo=False).classify("Exams are coming.")
    assert result.primary_emotion == "Fear" and result.source_label == "nervousness"
    assert result.confidence == pytest.approx(1 / (1 + np.exp(-3.0)), rel=1e-3)
    assert result.model_name == "fake/bert"


def test_demo_results_are_labelled():
    result = EmotionClassifier(DemoPredictor(), is_demo=True).classify("I feel nervous about deadlines.")
    assert result.is_demo is True and result.mode == "demo"
    assert "Demo Mode" in result.notice and "not a BERT prediction" in result.notice
    assert result.primary_emotion == "Fear"


def test_build_classifier_fallback_and_strict(monkeypatch):
    import emotion.classifier as module

    def _fail(*_, **__):
        raise ModelUnavailableError("no weights")

    monkeypatch.setattr(module, "TransformersPredictor", _fail)
    assert build_classifier("some/model", demo_mode=True).is_demo is True
    with pytest.raises(ModelUnavailableError):
        build_classifier("some/model", demo_mode=False)
    with pytest.raises(ModelUnavailableError):
        build_classifier("your_fine_tuned_goemotions_model", demo_mode=False)


def test_emotion_endpoint(client, auth_headers):
    r = client.post("/analysis/emotion", json={"text": "I am so grateful and happy today!"}, headers=auth_headers)
    assert r.status_code == 200
    emotion = r.json()["emotion"]
    assert emotion["primary_emotion"] == "Joy" and emotion["is_demo"] is True
    assert client.post("/analysis/emotion", json={}, headers=auth_headers).status_code == 422
    assert client.post("/analysis/emotion", json={"text": "  "}, headers=auth_headers).status_code == 422
