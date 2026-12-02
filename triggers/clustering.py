"""Cosine similarity, agglomerative clustering and cluster keyword extraction."""

from __future__ import annotations

from typing import Sequence

import numpy as np

# Words that appear in almost every journal entry and make poor theme labels.
JOURNAL_STOPWORDS: frozenset[str] = frozenset({
    "feel", "feeling", "feels", "felt", "today", "really", "just", "like", "think", "thinking",
    "day", "time", "things", "thing", "lot", "bit", "going", "got", "get", "getting", "im",
    "ive", "dont", "didnt", "cant", "week", "yesterday", "tonight", "morning", "little", "bit",
    "whenever", "keep", "kind", "maybe", "want", "know", "make", "made",
})


def cosine_similarity_matrix(embeddings: np.ndarray) -> np.ndarray:
    """Return the pairwise cosine similarity matrix for row vectors."""
    matrix = np.asarray(embeddings, dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    unit = matrix / norms
    return np.clip(unit @ unit.T, -1.0, 1.0)


def agglomerative_cluster(
    embeddings: np.ndarray,
    similarity_threshold: float = 0.70,
    linkage: str = "average",
) -> np.ndarray:
    """Cluster embeddings so that linked items have cosine similarity >= threshold.

    Uses scikit-learn's AgglomerativeClustering on a precomputed cosine distance
    matrix with ``distance_threshold = 1 - similarity_threshold``.

    Returns:
        An array of integer cluster labels, one per row.
    """
    if not 0.0 < similarity_threshold < 1.0:
        raise ValueError("similarity_threshold must be between 0 and 1 (exclusive).")
    if linkage not in {"average", "complete", "single"}:
        raise ValueError("linkage must be 'average', 'complete' or 'single' for cosine distances.")
    n = len(embeddings)
    if n == 0:
        return np.zeros(0, dtype=int)
    if n == 1:
        return np.zeros(1, dtype=int)

    from sklearn.cluster import AgglomerativeClustering

    distances = np.clip(1.0 - cosine_similarity_matrix(embeddings), 0.0, 2.0)
    np.fill_diagonal(distances, 0.0)
    params = {"n_clusters": None, "linkage": linkage, "distance_threshold": 1.0 - similarity_threshold}
    try:
        model = AgglomerativeClustering(metric="precomputed", **params)
    except TypeError:  # scikit-learn < 1.2 uses 'affinity'
        model = AgglomerativeClustering(affinity="precomputed", **params)
    return model.fit_predict(distances)


def extract_keywords(cluster_texts: Sequence[str], all_texts: Sequence[str], top_n: int = 5) -> list[str]:
    """Return distinctive terms for a cluster using a class-based TF-IDF score.

    Terms frequent inside the cluster but rare across all entries score highest.
    Bigrams are preferred as labels when they score close to the best unigram.
    """
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer

    stop_words = sorted(set(ENGLISH_STOP_WORDS) | JOURNAL_STOPWORDS)
    vectorizer = CountVectorizer(stop_words=stop_words, ngram_range=(1, 2), token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b")
    try:
        all_counts = vectorizer.fit_transform(list(all_texts))
    except ValueError:
        return []
    vocabulary = np.array(vectorizer.get_feature_names_out())
    doc_freq = np.asarray((all_counts > 0).sum(axis=0)).ravel()
    idf = np.log((1 + all_counts.shape[0]) / (1 + doc_freq)) + 1.0
    cluster_counts = np.asarray(vectorizer.transform(list(cluster_texts)).sum(axis=0)).ravel()
    cluster_doc_freq = np.asarray((vectorizer.transform(list(cluster_texts)) > 0).sum(axis=0)).ravel()
    # Reward terms shared by several entries in the cluster, not repeated in one.
    scores = cluster_counts * idf * (cluster_doc_freq / max(len(cluster_texts), 1))
    order = [i for i in np.argsort(-scores) if scores[i] > 0]
    terms = [str(vocabulary[i]) for i in order[: top_n * 3]]
    if not terms:
        return []
    best_score = scores[order[0]]
    # Only prefer a bigram label when it is shared by at least two entries in the cluster.
    # Bigrams are built after stop-word removal, so also require the phrase to occur verbatim.
    lowered = [t.lower() for t in cluster_texts]
    bigrams = [
        str(vocabulary[i]) for i in order
        if " " in vocabulary[i] and scores[i] >= 0.6 * best_score
        and sum(str(vocabulary[i]) in t for t in lowered) >= 2
    ]
    # Bigrams that are not verbatim, shared phrases (e.g. "stressed exams" after stop-word
    # removal) are dropped entirely; unigrams stay.
    unigram_terms = [t for t in terms if " " not in t]
    ranked = bigrams[:1] + [t for t in unigram_terms if t not in bigrams[:1]]
    # Drop unigrams already contained in a chosen bigram.
    chosen: list[str] = []
    for term in ranked:
        if any(term in c.split() for c in chosen if " " in c):
            continue
        chosen.append(term)
        if len(chosen) == top_n:
            break
    return chosen
