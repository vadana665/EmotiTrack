# Emotion model evaluation

This folder contains the code to measure the emotion classifier. **No evaluation
results are included in this repository**, because no fine-tuned model weights
ship with the project. Any accuracy or F1 figure you quote for EmotiTrack should
come from running this script on your own trained model.

## Files

| File | Purpose |
| --- | --- |
| `metrics.py` | NumPy implementations of accuracy, per-class precision/recall/F1, macro and weighted F1, confusion matrix, and multi-label micro/macro metrics |
| `evaluate_emotion_model.py` | Loads a model, runs it on the GoEmotions test split (or a local JSONL file) and writes a JSON report |
| `results/` | Created on first run; git-ignored |

## Running

```bash
# From the project root, with requirements.txt installed
python -m emotion.train --output-dir models/goemotions-bert          # optional: fine-tune first
python -m evaluation.evaluate_emotion_model --model models/goemotions-bert

# Local data instead of the Hugging Face Hub (one JSON object per line)
# {"text": "I can't wait for the trip", "labels": ["excitement"]}
python -m evaluation.evaluate_emotion_model --model models/goemotions-bert --data test.jsonl --limit 500
```

## What is measured

1. **Plutchik level (single-label).** Gold GoEmotions labels are mapped to
   Plutchik categories using `emotion/emotion_mapping.py`. Examples whose labels
   map to more than one category are skipped as ambiguous (the count is reported).
   The prediction is the classifier's `primary_emotion`. Reported: accuracy,
   macro precision, macro recall, macro-F1, weighted F1, per-class scores and a
   9×9 confusion matrix (8 Plutchik emotions + Neutral).
2. **GoEmotions level (multi-label, 28 labels).** Each label is predicted when
   its probability is at least `--threshold` (default 0.5). Reported: micro and
   macro precision/recall/F1 and subset (exact-match) accuracy.

Macro-F1 averages over classes that appear in the gold data, so rare emotions
count as much as common ones. GoEmotions is heavily imbalanced (neutral,
admiration and approval dominate), which is why macro-F1 is usually much lower
than accuracy.

## Demo heuristic

In `DEMO_MODE` the app uses a transparent keyword heuristic. The script refuses
to evaluate it unless you pass `--allow-demo`, and then the report is marked
`is_demo_heuristic: true` and the file name starts with `eval-demo-`. Treat those
numbers only as a baseline to compare a real model against, never as a BERT result.
