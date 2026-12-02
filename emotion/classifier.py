"""BERT/GoEmotions emotion classifier with Plutchik mapping.

Two predictor back-ends share one interface (``text -> {label: probability}``):

* :class:`TransformersPredictor` runs a real Hugging Face sequence-classification
  model fine-tuned on GoEmotions (for example a BERT checkpoint).
* :class:`DemoPredictor` is a transparent keyword heuristic used only in
  ``DEMO_MODE`` when the real model cannot be loaded. Its outputs are always
  flagged ``is_demo=True`` and must never be presented as BERT predictions.

:class:`EmotionClassifier` wraps a predictor, maps labels to Plutchik's eight
emotions and returns an :class:`EmotionPrediction`.
"""

from __future__ import annotations

import contextlib
import logging
import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Mapping, Protocol

from emotion.emotion_mapping import (
    GOEMOTIONS_LABELS,
    NEUTRAL_CATEGORY,
    aggregate_to_plutchik,
    load_mapping,
)
from emotion.preprocessing import preprocess_text

logger = logging.getLogger(__name__)

DEMO_NOTICE = (
    "Demo Mode: this emotion result is a demonstration produced by a simple keyword "
    "heuristic because the configured fine-tuned model is unavailable. It is not a BERT prediction."
)
AI_NOTICE = (
    "Emotion classification is an AI prediction and may be incorrect. "
    "It is not a medical or psychological diagnosis."
)


class ModelUnavailableError(RuntimeError):
    """Raised when the configured model cannot be loaded and demo mode is disabled."""


class Predictor(Protocol):
    """Callable returning a probability for each fine-grained emotion label."""

    name: str

    def __call__(self, text: str) -> dict[str, float]:  # pragma: no cover - protocol
        ...


def is_placeholder(value: str | None) -> bool:
    """Return True for unset or template values such as ``your_model_name``."""
    return not value or value.strip().lower().startswith("your_")


def _sigmoid(values: list[float]) -> list[float]:
    return [1.0 / (1.0 + math.exp(-v)) for v in values]


def _softmax(values: list[float]) -> list[float]:
    peak = max(values)
    exps = [math.exp(v - peak) for v in values]
    total = sum(exps)
    return [e / total for e in exps]


class TransformersPredictor:
    """Run a Hugging Face GoEmotions model and return label probabilities.

    Args:
        model_name: Hub id or local path of the fine-tuned checkpoint.
        activation: ``"sigmoid"`` (multi-label, as in GoEmotions), ``"softmax"``
            or ``"auto"`` (sigmoid if the model config declares multi-label).
        device: ``"cpu"``, ``"cuda"`` or ``None`` to auto-detect.
        max_length: Tokenizer truncation length.
        tokenizer / model: Optional pre-built objects (used for testing).
    """

    def __init__(
        self,
        model_name: str,
        activation: str = "auto",
        device: str | None = None,
        max_length: int = 256,
        tokenizer: Any = None,
        model: Any = None,
    ) -> None:
        self.name = model_name
        self.max_length = max_length
        self._torch: Any = None
        if tokenizer is None or model is None:
            try:
                import torch
                from transformers import AutoModelForSequenceClassification, AutoTokenizer
            except ImportError as exc:  # pragma: no cover - depends on environment
                raise ModelUnavailableError(
                    "transformers/torch are not installed; install requirements.txt to use the real model."
                ) from exc
            self._torch = torch
            logger.info("Loading emotion model '%s'", model_name)
            try:
                tokenizer = AutoTokenizer.from_pretrained(model_name)
                model = AutoModelForSequenceClassification.from_pretrained(model_name)
            except Exception as exc:  # noqa: BLE001 - HF raises many error types
                raise ModelUnavailableError(f"Could not load emotion model '{model_name}': {exc}") from exc
            if device is None:
                device = "cuda" if torch.cuda.is_available() else "cpu"
            model.to(device)
            model.eval()
        self.device = device
        self.tokenizer = tokenizer
        self.model = model

        config = getattr(model, "config", None)
        id2label = getattr(config, "id2label", None) or {}
        self.labels = [str(id2label[i]).lower() for i in sorted(id2label, key=int)] if id2label else list(GOEMOTIONS_LABELS)
        problem_type = getattr(config, "problem_type", None)
        if activation == "auto":
            activation = "sigmoid" if problem_type == "multi_label_classification" else "softmax"
        if activation not in {"sigmoid", "softmax"}:
            raise ValueError("activation must be 'sigmoid', 'softmax' or 'auto'")
        self.activation = activation
        unknown = [label for label in self.labels if label not in GOEMOTIONS_LABELS]
        if unknown:
            logger.warning("Model labels not in GoEmotions taxonomy (need a mapping override): %s", unknown)
        logger.info("Emotion model ready (%d labels, activation=%s)", len(self.labels), self.activation)

    def __call__(self, text: str) -> dict[str, float]:
        inputs = self.tokenizer(text, return_tensors="pt", truncation=True, max_length=self.max_length)
        if self._torch is not None and self.device:
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
        guard = self._torch.no_grad() if self._torch is not None else contextlib.nullcontext()
        with guard:
            outputs = self.model(**inputs)
        logits = outputs.logits.detach().cpu().numpy()[0].tolist()
        probabilities = _sigmoid(logits) if self.activation == "sigmoid" else _softmax(logits)
        return dict(zip(self.labels, probabilities))


class DemoPredictor:
    """Keyword heuristic that imitates the classifier interface for demos.

    This is NOT machine learning. It counts emotion keywords, adds a neutral
    baseline and normalises the scores. Every result it produces is flagged as
    demo output by :class:`EmotionClassifier`.
    """

    name = "demo-keyword-heuristic"

    KEYWORDS: dict[str, tuple[str, ...]] = {
        "nervousness": ("nervous", "anxious", "anxiety", "worried", "worry", "stress", "stressed",
                        "stressful", "overwhelmed", "tense", "panic", "pressure", "deadline", "deadlines"),
        "fear": ("scared", "afraid", "fear", "terrified", "dread", "frightened"),
        "sadness": ("sad", "down", "lonely", "alone", "cry", "cried", "empty", "hopeless", "miss", "unhappy", "tired"),
        "grief": ("grief", "grieving", "mourning", "passed away"),
        "disappointment": ("disappointed", "disappointing", "let down", "failed", "failure"),
        "remorse": ("sorry", "regret", "guilty", "guilt"),
        "joy": ("happy", "great", "wonderful", "fun", "glad", "enjoyed", "delighted", "good day"),
        "amusement": ("funny", "laughed", "laughing", "hilarious"),
        "excitement": ("excited", "thrilled", "can't wait", "cannot wait"),
        "relief": ("relaxing", "relaxed", "relief", "relieved", "calm", "peaceful"),
        "gratitude": ("thankful", "grateful", "gratitude", "appreciate"),
        "pride": ("proud", "accomplished", "achieved"),
        "love": ("love", "loved", "loving"),
        "caring": ("support", "supportive", "care", "cared", "kind"),
        "admiration": ("admire", "impressive", "inspiring"),
        "approval": ("agree", "good idea", "well done"),
        "optimism": ("hope", "hopeful", "looking forward", "optimistic"),
        "curiosity": ("curious", "wondering", "interested"),
        "desire": ("want to", "wish", "longing"),
        "anger": ("angry", "furious", "mad", "rage", "hate"),
        "annoyance": ("annoyed", "irritated", "frustrated", "frustrating", "annoying"),
        "disapproval": ("unfair", "disapprove"),
        "disgust": ("disgusted", "disgusting", "gross"),
        "embarrassment": ("embarrassed", "awkward", "ashamed"),
        "surprise": ("surprised", "unexpected", "shocked", "suddenly"),
        "confusion": ("confused", "unsure", "don't understand", "lost track"),
        "realization": ("realized", "realised", "noticed"),
    }
    NEUTRAL_BASELINE = 0.6

    def __init__(self) -> None:
        self._patterns = {
            label: re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b", re.IGNORECASE)
            for label, words in self.KEYWORDS.items()
        }

    def __call__(self, text: str) -> dict[str, float]:
        raw = {label: float(len(pattern.findall(text))) for label, pattern in self._patterns.items()}
        raw["neutral"] = self.NEUTRAL_BASELINE
        total = sum(raw.values())
        return {label: raw.get(label, 0.0) / total for label in GOEMOTIONS_LABELS}


@dataclass
class EmotionPrediction:
    """Structured emotion classification result."""

    primary_emotion: str
    confidence: float
    source_label: str
    all_emotions: list[dict[str, float | str]]
    source_labels: list[dict[str, float | str]]
    model_name: str
    is_demo: bool
    notice: str
    mode: str = field(init=False)

    def __post_init__(self) -> None:
        self.mode = "demo" if self.is_demo else "model"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EmotionClassifier:
    """Classify text and map the result to Plutchik's eight emotions."""

    def __init__(
        self,
        predictor: Predictor | Callable[[str], dict[str, float]],
        is_demo: bool,
        mapping: Mapping[str, str] | None = None,
        top_k: int = 3,
    ) -> None:
        self.predictor = predictor
        self.is_demo = is_demo
        self.mapping = dict(mapping) if mapping is not None else load_mapping()
        self.top_k = top_k
        self.model_name = getattr(predictor, "name", "custom-predictor")

    def classify(self, text: str) -> EmotionPrediction:
        """Return the primary Plutchik emotion, its confidence and all category scores."""
        clean = preprocess_text(text)
        probabilities = self.predictor(clean)
        if not probabilities:
            raise ModelUnavailableError("Predictor returned no probabilities.")
        ranked = sorted(probabilities.items(), key=lambda kv: kv[1], reverse=True)
        top_label, top_probability = ranked[0]
        primary = self.mapping.get(top_label.lower(), NEUTRAL_CATEGORY)

        category_scores = aggregate_to_plutchik(probabilities, self.mapping)
        all_emotions = [
            {"emotion": emotion, "confidence": round(score, 4)}
            for emotion, score in sorted(category_scores.items(), key=lambda kv: kv[1], reverse=True)
        ]
        source_labels = [
            {"label": label, "emotion": self.mapping.get(label.lower(), NEUTRAL_CATEGORY), "confidence": round(p, 4)}
            for label, p in ranked[: self.top_k]
        ]
        return EmotionPrediction(
            primary_emotion=primary,
            confidence=round(float(top_probability), 4),
            source_label=top_label,
            all_emotions=all_emotions,
            source_labels=source_labels,
            model_name=self.model_name,
            is_demo=self.is_demo,
            notice=DEMO_NOTICE if self.is_demo else AI_NOTICE,
        )


def build_classifier(
    model_name: str | None,
    demo_mode: bool,
    mapping_path: str | None = None,
    activation: str = "auto",
    device: str | None = None,
) -> EmotionClassifier:
    """Build the real classifier, falling back to demo mode only if allowed.

    Raises:
        ModelUnavailableError: if the model cannot be loaded and ``demo_mode`` is False.
    """
    mapping = load_mapping(mapping_path)
    if not is_placeholder(model_name):
        try:
            predictor = TransformersPredictor(model_name, activation=activation, device=device)  # type: ignore[arg-type]
            return EmotionClassifier(predictor, is_demo=False, mapping=mapping)
        except ModelUnavailableError as exc:
            if not demo_mode:
                raise
            logger.warning("Emotion model unavailable, using demo predictor: %s", exc)
    elif not demo_mode:
        raise ModelUnavailableError("MODEL_NAME is not configured and DEMO_MODE is disabled.")
    else:
        logger.warning("MODEL_NAME not configured; using demo emotion predictor (DEMO_MODE=true)")
    return EmotionClassifier(DemoPredictor(), is_demo=True, mapping=mapping)
