# triggers/ — recurring text themes / potential triggers

Groups a user's journal entries by meaning and labels the recurring groups.
The output is a **recurring text theme / potential trigger**: it shows that
similar topics keep appearing, not that a topic clinically causes an emotion.

| File | Responsibility |
| --- | --- |
| `embedder.py` | `SentenceTransformerEmbedder` (default `all-MiniLM-L6-v2`, L2-normalised) and `TfidfEmbedder` (lexical fallback, flagged `is_semantic=False`) |
| `clustering.py` | Cosine similarity matrix, agglomerative clustering with a similarity threshold, class-based TF-IDF keyword extraction |
| `detector.py` | `TriggerDetector`: embeds entries, clusters, filters by minimum size, labels themes and attaches associated emotions |

## Algorithm

1. Embed each entry (sentence-transformer vectors, unit length).
2. Build the cosine similarity matrix `S = E @ E.T`.
3. Run `sklearn.cluster.AgglomerativeClustering` on the precomputed distance
   `1 - S` with `average` linkage and `distance_threshold = 1 - TRIGGER_SIMILARITY_THRESHOLD`.
   With the default threshold 0.70, two groups merge only while their average
   pairwise similarity is at least 0.70.
4. Keep clusters with at least `TRIGGER_MIN_CLUSTER_SIZE` entries (default 2).
5. Label each cluster with c-TF-IDF: terms frequent in the cluster but rare in
   the user's other entries. A two-word phrase is used as the label only when it
   occurs verbatim in at least two entries of the cluster.
6. Attach the Plutchik emotions of the member entries, most frequent first, and a
   cohesion score (mean pairwise similarity).

## Output

```json
{
  "trigger": "project deadline",
  "keywords": ["project deadline", "nervous", "deadlines"],
  "frequency": 3,
  "entry_ids": [4, 9, 12],
  "associated_emotions": ["Fear", "Sadness"],
  "cohesion": 0.74,
  "description": "Recurring text theme / potential trigger (not a clinically validated cause)"
}
```

Only labels, keywords, ids and emotions are stored in the `trigger_clusters`
table; raw text is never copied there.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `SENTENCE_MODEL_NAME` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model |
| `TRIGGER_SIMILARITY_THRESHOLD` | `0.70` | Cosine similarity to group entries (semantic embeddings) |
| `TRIGGER_FALLBACK_SIMILARITY_THRESHOLD` | `0.20` | Threshold used with the TF-IDF fallback, whose similarities are much lower |
| `TRIGGER_MIN_CLUSTER_SIZE` | `2` | Minimum entries for a recurring theme |

## Demo mode

Without `sentence-transformers` (or if the model cannot load) and with
`DEMO_MODE=true`, the TF-IDF embedder is used. Results then carry
`is_semantic: false` and a notice that grouping reflects shared words, not
meaning. On the bundled demo entries it finds themes such as "exams" and
"project deadline".
