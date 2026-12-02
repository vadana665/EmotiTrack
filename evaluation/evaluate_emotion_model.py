"""Evaluate a fine-tuned GoEmotions model at the GoEmotions (28-label) and Plutchik (8+Neutral) levels.

Usage:

    # GoEmotions test split from the Hugging Face Hub (needs `datasets` + network)
    python -m evaluation.evaluate_emotion_model --model models/goemotions-bert

    # Or a local JSONL file with {"text": "...", "labels": ["joy", ...]} per line
    python -m evaluation.evaluate_emotion_model --model models/goemotions-bert --data my_test.jsonl

Results are written to ``evaluation/results/`` (git-ignored). Nothing is reported
unless you actually run this script against a real model. The DemoPredictor
keyword heuristic is refused unless ``--allow-demo`` is passed, and then the
output is labelled as a demo baseline, never as a BERT result.

Plutchik-level protocol: each example's gold GoEmotions labels are mapped with
the configured Plutchik mapping; only examples whose labels map to exactly one
category are kept (multi-category examples are ambiguous for single-label
scoring and are counted in ``skipped_ambiguous``). The prediction is the
classifier's primary Plutchik emotion.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from emotion.classifier import DemoPredictor, EmotionClassifier, TransformersPredictor  # noqa: E402
from emotion.emotion_mapping import GOEMOTIONS_LABELS, NEUTRAL_CATEGORY, PLUTCHIK_EMOTIONS, load_mapping  # noqa: E402
from evaluation.metrics import format_confusion_matrix, multi_label_report, single_label_report  # noqa: E402

logger = logging.getLogger("evaluation")
RESULTS_DIR = Path(__file__).resolve().parent / "results"


def load_examples(data_path: str | None, split: str, limit: int | None) -> list[tuple[str, list[str]]]:
    """Return (text, gold GoEmotions labels) pairs."""
    examples: list[tuple[str, list[str]]] = []
    if data_path:
        with open(data_path, encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    row = json.loads(line)
                    examples.append((row["text"], [str(x).lower() for x in row["labels"]]))
    else:
        try:
            from datasets import load_dataset
        except ImportError as exc:
            raise SystemExit("Install `datasets` or pass --data with a local JSONL file.") from exc
        dataset = load_dataset("google-research-datasets/go_emotions", "simplified")[split]
        names = dataset.features["labels"].feature.names
        examples = [(row["text"], [names[i] for i in row["labels"]]) for row in dataset]
    return examples[:limit] if limit else examples


def evaluate(classifier: EmotionClassifier, examples: Iterable[tuple[str, list[str]]], threshold: float) -> dict:
    mapping = classifier.mapping
    y_true_cat, y_pred_cat = [], []
    skipped_ambiguous = skipped_invalid = 0
    labels = list(GOEMOTIONS_LABELS)
    ml_true, ml_pred = [], []
    for text, gold in examples:
        try:
            probabilities = classifier.predictor(text)
            prediction = classifier.classify(text)
        except Exception:  # noqa: BLE001 - e.g. empty text after preprocessing
            skipped_invalid += 1
            continue
        ml_true.append([label in gold for label in labels])
        ml_pred.append([probabilities.get(label, 0.0) >= threshold for label in labels])
        categories = {mapping.get(label, NEUTRAL_CATEGORY) for label in gold}
        if len(categories) != 1:
            skipped_ambiguous += 1
            continue
        y_true_cat.append(categories.pop())
        y_pred_cat.append(prediction.primary_emotion)

    plutchik_labels = [*PLUTCHIK_EMOTIONS, NEUTRAL_CATEGORY]
    return {
        "plutchik": single_label_report(y_true_cat, y_pred_cat, plutchik_labels)
        | {"skipped_ambiguous": skipped_ambiguous, "skipped_invalid": skipped_invalid},
        "goemotions_multilabel": multi_label_report(np.array(ml_true), np.array(ml_pred), labels)
        | {"threshold": threshold} if ml_true else {},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the EmotiTrack emotion classifier.")
    parser.add_argument("--model", help="Hub id or local path of the fine-tuned model (defaults to MODEL_NAME)")
    parser.add_argument("--data", help="Local JSONL test file (text, labels). Defaults to GoEmotions from the Hub.")
    parser.add_argument("--split", default="test")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--threshold", type=float, default=0.5, help="Multi-label decision threshold")
    parser.add_argument("--mapping", help="Optional Plutchik mapping JSON override")
    parser.add_argument("--allow-demo", action="store_true", help="Evaluate the keyword demo heuristic (baseline only)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    import os
    model_name = args.model or os.getenv("MODEL_NAME", "")
    mapping = load_mapping(args.mapping)
    if model_name and not model_name.startswith("your_"):
        classifier = EmotionClassifier(TransformersPredictor(model_name), is_demo=False, mapping=mapping)
    elif args.allow_demo:
        logger.warning("Evaluating the DEMO keyword heuristic. These numbers are NOT BERT results.")
        classifier = EmotionClassifier(DemoPredictor(), is_demo=True, mapping=mapping)
    else:
        raise SystemExit("No model configured. Pass --model (or set MODEL_NAME). "
                         "Use --allow-demo only to measure the demo heuristic baseline.")

    examples = load_examples(args.data, args.split, args.limit)
    logger.info("Evaluating %d examples with %s", len(examples), classifier.model_name)
    results = evaluate(classifier, examples, args.threshold)
    results["meta"] = {
        "model": classifier.model_name, "is_demo_heuristic": classifier.is_demo,
        "data": args.data or f"google-research-datasets/go_emotions (simplified, {args.split})",
        "n_examples": len(examples), "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }

    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out = RESULTS_DIR / f"eval-{'demo-' if classifier.is_demo else ''}{stamp}.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    p = results["plutchik"]
    print(f"\nPlutchik level ({p['n_samples']} single-category examples, {p['skipped_ambiguous']} ambiguous skipped)")
    print(f"  accuracy={p['accuracy']:.4f}  macro-P={p['macro_precision']:.4f}  "
          f"macro-R={p['macro_recall']:.4f}  macro-F1={p['macro_f1']:.4f}")
    print(format_confusion_matrix(p["confusion_matrix"], p["labels"]))
    if results["goemotions_multilabel"]:
        m = results["goemotions_multilabel"]
        print(f"\nGoEmotions 28-label (threshold {args.threshold}): micro-F1={m['micro_f1']:.4f}  "
              f"macro-F1={m['macro_f1']:.4f}  subset-acc={m['subset_accuracy']:.4f}")
    if classifier.is_demo:
        print("\nNOTE: demo keyword heuristic baseline, not a BERT model.")
    print(f"\nFull results: {out}")


if __name__ == "__main__":
    main()
