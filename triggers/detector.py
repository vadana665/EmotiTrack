"""Detect recurring text themes (potential triggers) across journal entries.

A "trigger cluster" here is a group of entries whose embeddings are similar
above a configurable threshold. It is a *recurring text theme / potential
trigger*, not a clinically validated psychological trigger.
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

import numpy as np

from triggers.clustering import agglomerative_cluster, cosine_similarity_matrix, extract_keywords
from triggers.embedder import Embedder

logger = logging.getLogger(__name__)

THEME_DESCRIPTION = "Recurring text theme / potential trigger (not a clinically validated cause)"


@dataclass
class TriggerEntry:
    """Minimal entry information needed for clustering."""

    entry_id: int
    text: str
    emotion: str | None = None


@dataclass
class TriggerCluster:
    """A recurring theme found in several entries."""

    trigger: str
    keywords: list[str]
    frequency: int
    entry_ids: list[int]
    associated_emotions: list[str]
    cohesion: float
    description: str = THEME_DESCRIPTION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TriggerDetectionResult:
    clusters: list[TriggerCluster]
    entries_analyzed: int
    similarity_threshold: float
    embedder: str
    is_semantic: bool
    notice: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["clusters"] = [c.to_dict() for c in self.clusters]
        return data


class TriggerDetector:
    """Embed entries, cluster them and label recurring themes.

    Args:
        embedder: Any object with ``embed(texts) -> ndarray``.
        similarity_threshold: Minimum cosine similarity for entries to group (default 0.70).
        min_cluster_size: Minimum entries for a group to count as recurring.
        linkage: Agglomerative linkage strategy.
    """

    def __init__(
        self,
        embedder: Embedder,
        similarity_threshold: float = 0.70,
        min_cluster_size: int = 2,
        linkage: str = "average",
        max_associated_emotions: int = 3,
    ) -> None:
        self.embedder = embedder
        self.similarity_threshold = similarity_threshold
        self.min_cluster_size = max(2, min_cluster_size)
        self.linkage = linkage
        self.max_associated_emotions = max_associated_emotions

    def detect(self, entries: Sequence[TriggerEntry]) -> TriggerDetectionResult:
        """Return recurring theme clusters sorted by frequency."""
        entries = [e for e in entries if e.text and e.text.strip()]
        is_semantic = bool(getattr(self.embedder, "is_semantic", False))
        notice = "" if is_semantic else (
            "Demo Mode: themes were grouped with lexical TF-IDF similarity because the "
            "sentence-embedding model is unavailable. Results reflect shared words, not semantic meaning."
        )
        result = TriggerDetectionResult(
            clusters=[],
            entries_analyzed=len(entries),
            similarity_threshold=self.similarity_threshold,
            embedder=getattr(self.embedder, "name", "custom"),
            is_semantic=is_semantic,
            notice=notice,
        )
        if len(entries) < self.min_cluster_size:
            return result

        texts = [e.text for e in entries]
        embeddings = self.embedder.embed(texts)
        labels = agglomerative_cluster(embeddings, self.similarity_threshold, self.linkage)
        similarity = cosine_similarity_matrix(embeddings)

        clusters: list[TriggerCluster] = []
        for label in sorted(set(labels.tolist())):
            members = np.where(labels == label)[0]
            if len(members) < self.min_cluster_size:
                continue
            member_texts = [texts[i] for i in members]
            keywords = extract_keywords(member_texts, texts)
            if not keywords:
                continue
            block = similarity[np.ix_(members, members)]
            cohesion = float((block.sum() - len(members)) / (len(members) * (len(members) - 1)))
            emotions = Counter(entries[i].emotion for i in members if entries[i].emotion)
            clusters.append(
                TriggerCluster(
                    trigger=keywords[0],
                    keywords=keywords,
                    frequency=len(members),
                    entry_ids=[entries[i].entry_id for i in members],
                    associated_emotions=[e for e, _ in emotions.most_common(self.max_associated_emotions)],
                    cohesion=round(cohesion, 4),
                )
            )
        clusters.sort(key=lambda c: (-c.frequency, -c.cohesion))
        result.clusters = clusters
        logger.info("Trigger detection: %d entries -> %d recurring themes", len(entries), len(clusters))
        return result
