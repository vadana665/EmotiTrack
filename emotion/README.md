# emotion/ — BERT emotion classification with Plutchik mapping

Framework-independent module (no FastAPI imports) used by the backend and by
the evaluation scripts.

| File | Responsibility |
| --- | --- |
| `preprocessing.py` | Validation (empty/too long), Unicode normalisation, URL/e-mail masking, whitespace clean-up |
| `emotion_mapping.py` | The 28 GoEmotions labels, the default Plutchik mapping with a documented rationale, JSON override loading, score aggregation |
| `classifier.py` | `TransformersPredictor` (Hugging Face model), `DemoPredictor` (labelled keyword heuristic), `EmotionClassifier`, `build_classifier` |
| `train.py` | Fine-tunes `bert-base-uncased` on GoEmotions (multi-label, BCE loss) |

## Pipeline

```text
text -> preprocess_text -> tokenizer -> BERT -> logits -> sigmoid/softmax
     -> 28 GoEmotions probabilities -> Plutchik mapping -> primary emotion + scores
```

The activation is chosen automatically: GoEmotions checkpoints fine-tuned with
`problem_type="multi_label_classification"` use a sigmoid per label; single-label
models use softmax. Override with `EMOTION_ACTIVATION`.

## Output

```json
{
  "primary_emotion": "Sadness",
  "confidence": 0.62,
  "source_label": "disappointment",
  "all_emotions": [{"emotion": "Sadness", "confidence": 0.62}, {"emotion": "Fear", "confidence": 0.08}],
  "source_labels": [{"label": "disappointment", "emotion": "Sadness", "confidence": 0.62}],
  "model_name": "models/goemotions-bert",
  "is_demo": false,
  "notice": "Emotion classification is an AI prediction and may be incorrect..."
}
```

`confidence` is the probability of the top GoEmotions label. A Plutchik
category's score is the maximum probability among the GoEmotions labels mapped
to it (max, not sum, so multi-label sigmoid outputs stay in [0, 1]).

## Mapping

All 28 labels are mapped. Some GoEmotions labels are Plutchik *dyads*
(combinations of two basic emotions); the default assigns each to the closer
basic emotion, e.g. `love -> Trust` (joy + trust), `optimism -> Anticipation`,
`disapproval -> Disgust`, `embarrassment -> Fear`, `remorse -> Sadness`.
`neutral` maps to a separate `Neutral` bucket rather than being forced into one
of the eight. The full rationale is in `MAPPING_RATIONALE`.

To change it, write a JSON file `{"love": "Joy", ...}` and set
`EMOTION_MAPPING_PATH`. Unknown labels or categories are rejected with a log warning.

## Using a model

```bash
python -m emotion.train --output-dir models/goemotions-bert   # GPU recommended
# then in .env
MODEL_NAME=models/goemotions-bert     # or a Hugging Face Hub id
```

Any Hub model whose `id2label` uses GoEmotions label names works without code
changes. Models with other label names need a mapping override.

## Demo mode

If `MODEL_NAME` is unset/placeholder or fails to load and `DEMO_MODE=true`, the
`DemoPredictor` keyword heuristic is used. Every result then has
`is_demo: true`, `model_name: "demo-keyword-heuristic"` and a notice stating it
is not a BERT prediction. With `DEMO_MODE=false` a missing model is a startup error.
