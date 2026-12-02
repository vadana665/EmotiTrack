"""Emotion detection package: preprocessing, BERT/GoEmotions classification and Plutchik mapping."""

from emotion.classifier import (
    DemoPredictor,
    EmotionClassifier,
    EmotionPrediction,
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

__all__ = [
    "DEFAULT_PLUTCHIK_MAPPING",
    "GOEMOTIONS_LABELS",
    "NEUTRAL_CATEGORY",
    "PLUTCHIK_EMOTIONS",
    "DemoPredictor",
    "EmotionClassifier",
    "EmotionPrediction",
    "ModelUnavailableError",
    "TextValidationError",
    "TransformersPredictor",
    "aggregate_to_plutchik",
    "build_classifier",
    "load_mapping",
    "map_to_plutchik",
    "preprocess_text",
]
