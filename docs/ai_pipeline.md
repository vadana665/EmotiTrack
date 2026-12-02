# AI pipeline

## 1. Emotion classification (BERT on GoEmotions)

* **Model:** `bert-base-uncased` fine-tuned on GoEmotions (58k Reddit comments,
  27 emotions + neutral, multi-label) with `emotion/train.py`
  (BCE loss, `problem_type="multi_label_classification"`). Any compatible
  Hub checkpoint can be used via `MODEL_NAME`.
* **Inference:** preprocess → tokenize (max 256 tokens) → logits → sigmoid
  (multi-label) or softmax → 28 label probabilities.
* **Plutchik mapping:** each GoEmotions label maps to one of Joy, Trust, Fear,
  Surprise, Sadness, Disgust, Anger, Anticipation, or `Neutral`. Category score =
  max probability of its labels. Primary emotion = category of the top label.
  Mapping is configurable (`EMOTION_MAPPING_PATH`); rationale in `emotion/emotion_mapping.py`.
* **Limitations:** GoEmotions is English Reddit text and imbalanced; journal
  language differs, so predictions can be wrong. Confidence is a model probability,
  not a measure of how the user feels.

## 2. Recurring themes / potential triggers

* **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` (384-dim, normalised).
* **Similarity:** cosine similarity matrix.
* **Clustering:** agglomerative clustering, average linkage, precomputed cosine
  distance, `distance_threshold = 1 - TRIGGER_SIMILARITY_THRESHOLD` (default 0.70).
* **Labelling:** class-based TF-IDF keywords; bigram labels only when the phrase
  appears verbatim in ≥ 2 member entries.
* **Output:** theme label, keywords, frequency, entry ids, associated emotions,
  cohesion. Always described as a *recurring text theme / potential trigger*, never
  a cause.

## 3. Trend analytics

`analytics/` computes emotion frequency, distribution (Plutchik only; Neutral
counted separately), dominant and most recent emotion, average confidence per
emotion, recurring emotions, longest consecutive run, daily and ISO-weekly
buckets, and a comparison of the last 7 days against the 7 before (changes of
≥ 10 percentage points are reported as notable).

## 4. RAG chatbot

1. Input safety check (crisis → safety response, LLM not called).
2. Retrieve top-k chunks from the knowledge base (`data/knowledge_base/*.md`,
   chunked with LangChain's `RecursiveCharacterTextSplitter`).
3. Build the prompt: system rules (not a therapist, no diagnosis, use only the
   numbered context, cite sources, suggest professional help when appropriate),
   optional aggregated user patterns, last turns of history, the question.
4. OpenAI chat completion (`OPENAI_MODEL`), timeout and retries configured.
5. Output safety check replaces diagnostic claims, therapist impersonation and
   medication dosing with a safe message.
6. Return reply, mode, deduplicated citations and disclaimer.

## 5. Analysis summary

`POST /analysis/analyze` asks the LLM for JSON (`summary`, `recommendations`)
from the emotion label, confidence, theme labels, trend sentence and retrieved
guidance. The raw journal text is not included. Each field passes the output
safety check. Without an LLM a template summary is used and labelled.

## 6. Safety layer (`ai/safety.py`)

| Check | Examples | Action |
| --- | --- | --- |
| Crisis language | suicide, self-harm, "want to die" | Skip LLM, return supportive message + crisis resources |
| Harmful request | lethal dose, methods | Same as crisis |
| Distress | hopeless, can't cope, panic attack | Answer normally, attach resources |
| Diagnosis request | "do I have depression?" | Prompt instructs the model to decline diagnosing |
| Output checks | "you have depression", "as your therapist", "take 50 mg" | Replace the reply |

Pattern matching is a baseline, not a guarantee: it misses paraphrases and can
over-trigger. A production system should add a trained risk classifier and
human escalation. Crisis contacts live in `data/crisis_resources.json` and must be
verified for the deployment region.

## 7. Evaluation

See `evaluation/README.md`. No results are bundled; run the script on your model.
