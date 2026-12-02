"""Mapping from the 28 GoEmotions labels to Plutchik's 8 basic emotions.

GoEmotions (Demszky et al., 2020) defines 27 emotion labels plus ``neutral``.
Plutchik's wheel has 8 primary emotions. Several GoEmotions labels correspond to
Plutchik *dyads* (blends of two primaries); for those we pick the closest single
primary and record the reasoning in ``MAPPING_RATIONALE`` so the choice is
auditable and can be overridden.

``neutral`` has no Plutchik counterpart. It maps to the special ``Neutral``
category, which is reported separately and excluded from the 8-emotion
distribution charts.

The mapping is configurable: point ``EMOTION_MAPPING_PATH`` at a JSON file of
``{"goemotions_label": "PlutchikEmotion"}`` pairs to override individual entries.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Mapping

logger = logging.getLogger(__name__)

PLUTCHIK_EMOTIONS: tuple[str, ...] = (
    "Joy",
    "Trust",
    "Fear",
    "Surprise",
    "Sadness",
    "Disgust",
    "Anger",
    "Anticipation",
)

NEUTRAL_CATEGORY = "Neutral"

GOEMOTIONS_LABELS: tuple[str, ...] = (
    "admiration", "amusement", "anger", "annoyance", "approval", "caring",
    "confusion", "curiosity", "desire", "disappointment", "disapproval",
    "disgust", "embarrassment", "excitement", "fear", "gratitude", "grief",
    "joy", "love", "nervousness", "optimism", "pride", "realization",
    "relief", "remorse", "sadness", "surprise", "neutral",
)

DEFAULT_PLUTCHIK_MAPPING: dict[str, str] = {
    "admiration": "Trust",
    "amusement": "Joy",
    "anger": "Anger",
    "annoyance": "Anger",
    "approval": "Trust",
    "caring": "Trust",
    "confusion": "Surprise",
    "curiosity": "Anticipation",
    "desire": "Anticipation",
    "disappointment": "Sadness",
    "disapproval": "Disgust",
    "disgust": "Disgust",
    "embarrassment": "Fear",
    "excitement": "Joy",
    "fear": "Fear",
    "gratitude": "Joy",
    "grief": "Sadness",
    "joy": "Joy",
    "love": "Trust",
    "nervousness": "Fear",
    "optimism": "Anticipation",
    "pride": "Joy",
    "realization": "Surprise",
    "relief": "Joy",
    "remorse": "Sadness",
    "sadness": "Sadness",
    "surprise": "Surprise",
    "neutral": NEUTRAL_CATEGORY,
}

MAPPING_RATIONALE: dict[str, str] = {
    "admiration": "Admiration is Plutchik's high-intensity form of Trust.",
    "amusement": "A mild, playful form of Joy.",
    "anger": "Direct match.",
    "annoyance": "Annoyance is Plutchik's low-intensity form of Anger.",
    "approval": "Acceptance of something or someone; low-intensity Trust.",
    "caring": "Warmth and concern toward others; closest to Trust.",
    "confusion": "Reaction to the unexpected or unclear; closest to Surprise.",
    "curiosity": "Forward-looking interest; Plutchik's 'interest' is low-intensity Anticipation.",
    "desire": "Wanting something in the future; closest to Anticipation.",
    "disappointment": "Plutchik dyad of Surprise + Sadness; Sadness is the dominant component.",
    "disapproval": "Plutchik dyad of Surprise + Sadness in some versions; here mapped to Disgust as rejection of something.",
    "disgust": "Direct match.",
    "embarrassment": "Shame-like; Plutchik's shame is Fear + Disgust. Fear (social threat) chosen.",
    "excitement": "High-arousal positive state; mapped to Joy (could also be Anticipation).",
    "fear": "Direct match.",
    "gratitude": "Positive response to receiving something good; mapped to Joy.",
    "grief": "Plutchik's high-intensity form of Sadness.",
    "joy": "Direct match.",
    "love": "Plutchik dyad of Joy + Trust; Trust chosen to keep Joy from absorbing most positive labels.",
    "nervousness": "Apprehension is Plutchik's low-intensity form of Fear.",
    "optimism": "Plutchik dyad of Anticipation + Joy; Anticipation chosen (future-oriented).",
    "pride": "Positive self-evaluation; mapped to Joy.",
    "realization": "Sudden understanding; closest to Surprise.",
    "relief": "Release of tension after a threat passes; mapped to Joy.",
    "remorse": "Plutchik dyad of Sadness + Disgust; Sadness chosen.",
    "sadness": "Direct match.",
    "surprise": "Direct match.",
    "neutral": "No Plutchik counterpart; tracked separately as Neutral.",
}

VALID_CATEGORIES: frozenset[str] = frozenset(PLUTCHIK_EMOTIONS) | {NEUTRAL_CATEGORY}


def validate_mapping(mapping: Mapping[str, str]) -> None:
    """Raise ``ValueError`` if a mapping target is not a Plutchik emotion or Neutral."""
    invalid = {k: v for k, v in mapping.items() if v not in VALID_CATEGORIES}
    if invalid:
        raise ValueError(f"Invalid Plutchik targets in mapping: {invalid}")


def load_mapping(path: str | Path | None = None) -> dict[str, str]:
    """Return the default mapping, optionally overridden by a JSON file.

    Args:
        path: Optional path to a JSON object of ``label -> Plutchik emotion`` overrides.

    Returns:
        A complete mapping dictionary (lower-cased keys).
    """
    mapping = dict(DEFAULT_PLUTCHIK_MAPPING)
    if path:
        override_path = Path(path)
        if not override_path.is_file():
            raise FileNotFoundError(f"Emotion mapping override not found: {override_path}")
        overrides = json.loads(override_path.read_text(encoding="utf-8"))
        if not isinstance(overrides, dict):
            raise ValueError("Emotion mapping override must be a JSON object")
        overrides = {str(k).lower(): str(v) for k, v in overrides.items()}
        validate_mapping(overrides)
        mapping.update(overrides)
        logger.info("Loaded %d emotion mapping overrides", len(overrides))
    validate_mapping(mapping)
    return mapping


def map_to_plutchik(label: str, mapping: Mapping[str, str] | None = None) -> str | None:
    """Map a single GoEmotions label to its Plutchik category (``None`` if unknown)."""
    table = mapping if mapping is not None else DEFAULT_PLUTCHIK_MAPPING
    return table.get(label.lower().strip())


def aggregate_to_plutchik(
    label_probabilities: Mapping[str, float],
    mapping: Mapping[str, str] | None = None,
) -> dict[str, float]:
    """Collapse fine-grained label probabilities into Plutchik categories.

    Each category's score is the *maximum* probability among its source labels.
    Using the max (not the sum) keeps scores in ``[0, 1]`` for multi-label
    sigmoid models, where summed probabilities could exceed 1.

    Unknown labels are ignored (and logged once per call).
    """
    table = mapping if mapping is not None else DEFAULT_PLUTCHIK_MAPPING
    scores: dict[str, float] = {}
    unknown: list[str] = []
    for label, probability in label_probabilities.items():
        category = table.get(label.lower().strip())
        if category is None:
            unknown.append(label)
            continue
        scores[category] = max(scores.get(category, 0.0), float(probability))
    if unknown:
        logger.warning("Ignoring labels without a Plutchik mapping: %s", sorted(unknown))
    return scores
