"""Embedding similarity, agglomerative clustering and theme detection."""

import numpy as np
import pytest

from triggers.clustering import agglomerative_cluster, cosine_similarity_matrix, extract_keywords
from triggers.detector import TriggerDetector, TriggerEntry
from triggers.embedder import TfidfEmbedder


class FixedEmbedder:
    """Returns pre-set vectors so clustering can be tested deterministically."""

    name = "fixed"
    is_semantic = True

    def __init__(self, vectors):
        self.vectors = np.asarray(vectors, dtype=np.float32)

    def embed(self, texts):
        return self.vectors[: len(texts)]


def test_cosine_similarity():
    sim = cosine_similarity_matrix(np.array([[1, 0], [1, 0], [0, 1]]))
    assert sim[0, 1] == pytest.approx(1.0) and sim[0, 2] == pytest.approx(0.0)


def test_clustering_respects_threshold():
    vectors = np.array([[1.0, 0.05], [0.98, 0.1], [0.0, 1.0], [0.05, 0.97]])
    labels = agglomerative_cluster(vectors, similarity_threshold=0.9)
    assert labels[0] == labels[1] and labels[2] == labels[3] and labels[0] != labels[2]
    # A near-zero threshold merges everything
    assert len(set(agglomerative_cluster(vectors, similarity_threshold=0.01))) == 1


def test_invalid_threshold():
    with pytest.raises(ValueError):
        agglomerative_cluster(np.eye(2), similarity_threshold=1.5)


def test_keywords_prefer_distinctive_terms():
    cluster = ["stressed about exams and revision", "exams revision again, stressed"]
    everything = cluster + ["relaxing weekend with friends", "friends dinner laughing"]
    keywords = extract_keywords(cluster, everything)
    assert "exams" in keywords[:3] and "friends" not in keywords


def test_detector_groups_recurring_themes():
    entries = [
        TriggerEntry(1, "exam stress", "Fear"), TriggerEntry(2, "exam stress again", "Fear"),
        TriggerEntry(3, "exam stress tomorrow", "Sadness"), TriggerEntry(4, "lovely walk", "Joy"),
    ]
    embedder = FixedEmbedder([[1, 0], [0.99, 0.05], [0.97, 0.1], [0, 1]])
    result = TriggerDetector(embedder, similarity_threshold=0.7).detect(entries)
    assert len(result.clusters) == 1
    cluster = result.clusters[0]
    assert cluster.frequency == 3 and set(cluster.entry_ids) == {1, 2, 3}
    assert cluster.associated_emotions[0] == "Fear"
    assert "potential trigger" in cluster.description and "not a clinically validated" in cluster.description


def test_detector_configurable_threshold():
    entries = [TriggerEntry(i, f"text {i}") for i in range(3)]
    embedder = FixedEmbedder([[1, 0], [0.8, 0.6], [0.6, 0.8]])  # pairwise sims 0.8 / 0.96 / 0.6
    strict = TriggerDetector(embedder, similarity_threshold=0.95).detect(entries)
    loose = TriggerDetector(embedder, similarity_threshold=0.5).detect(entries)
    assert sum(c.frequency for c in strict.clusters) <= 2
    assert loose.clusters and loose.clusters[0].frequency == 3


def test_tfidf_fallback_is_flagged():
    entries = [TriggerEntry(1, "deadline pressure at work"), TriggerEntry(2, "work deadline pressure again")]
    result = TriggerDetector(TfidfEmbedder(), similarity_threshold=0.2).detect(entries)
    assert result.is_semantic is False and "Demo Mode" in result.notice
    assert result.clusters and result.clusters[0].frequency == 2


def test_too_few_entries():
    assert TriggerDetector(TfidfEmbedder()).detect([TriggerEntry(1, "only one")]).clusters == []


def test_trigger_endpoint(client, auth_headers):
    for text in ["Stressed about exams and revision.", "Exams again, stressed about revision.",
                 "Relaxing weekend with friends.", "Dinner and laughing with friends, relaxing."]:
        client.post("/journal", json={"content": text}, headers=auth_headers)
    r = client.post("/analysis/trigger", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["entries_analyzed"] == 4 and body["is_semantic"] is False
    assert body["clusters"]
    stored = client.get("/analysis/triggers", headers=auth_headers).json()
    assert len(stored) == len(body["clusters"])
