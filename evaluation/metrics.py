"""Classification metrics implemented with NumPy (no fabricated numbers: everything is computed).

Single-label metrics are used for the Plutchik-level evaluation; multi-label
metrics are used for the 28-label GoEmotions evaluation.
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np


def confusion_matrix(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> np.ndarray:
    """Rows = true label, columns = predicted label."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length")
    index = {label: i for i, label in enumerate(labels)}
    matrix = np.zeros((len(labels), len(labels)), dtype=int)
    for t, p in zip(y_true, y_pred):
        if t in index and p in index:
            matrix[index[t], index[p]] += 1
    return matrix


def _safe_div(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    return np.divide(num, den, out=np.zeros_like(num, dtype=float), where=den != 0)


def per_class_scores(matrix: np.ndarray) -> dict[str, np.ndarray]:
    tp = np.diag(matrix).astype(float)
    precision = _safe_div(tp, matrix.sum(axis=0).astype(float))
    recall = _safe_div(tp, matrix.sum(axis=1).astype(float))
    f1 = _safe_div(2 * precision * recall, precision + recall)
    return {"precision": precision, "recall": recall, "f1": f1, "support": matrix.sum(axis=1)}


def single_label_report(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> dict[str, Any]:
    """Accuracy, per-class precision/recall/F1, macro and weighted averages, confusion matrix."""
    matrix = confusion_matrix(y_true, y_pred, labels)
    scores = per_class_scores(matrix)
    support = scores["support"].astype(float)
    present = support > 0  # macro average over classes that occur in y_true
    total = matrix.sum()
    report: dict[str, Any] = {
        "n_samples": int(total),
        "accuracy": float(np.trace(matrix) / total) if total else 0.0,
        "macro_precision": float(scores["precision"][present].mean()) if present.any() else 0.0,
        "macro_recall": float(scores["recall"][present].mean()) if present.any() else 0.0,
        "macro_f1": float(scores["f1"][present].mean()) if present.any() else 0.0,
        "weighted_f1": float((scores["f1"] * support).sum() / support.sum()) if support.sum() else 0.0,
        "per_class": {
            label: {"precision": float(scores["precision"][i]), "recall": float(scores["recall"][i]),
                    "f1": float(scores["f1"][i]), "support": int(scores["support"][i])}
            for i, label in enumerate(labels)
        },
        "labels": list(labels),
        "confusion_matrix": matrix.tolist(),
    }
    return report


def multi_label_report(y_true: np.ndarray, y_pred: np.ndarray, labels: Sequence[str]) -> dict[str, Any]:
    """Micro/macro precision, recall, F1 and exact-match (subset) accuracy for binary indicator matrices."""
    y_true = np.asarray(y_true, dtype=bool)
    y_pred = np.asarray(y_pred, dtype=bool)
    if y_true.shape != y_pred.shape:
        raise ValueError("y_true and y_pred must have the same shape")
    tp = (y_true & y_pred).sum(axis=0).astype(float)
    fp = (~y_true & y_pred).sum(axis=0).astype(float)
    fn = (y_true & ~y_pred).sum(axis=0).astype(float)
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = _safe_div(2 * precision * recall, precision + recall)
    micro_p = tp.sum() / (tp.sum() + fp.sum()) if (tp.sum() + fp.sum()) else 0.0
    micro_r = tp.sum() / (tp.sum() + fn.sum()) if (tp.sum() + fn.sum()) else 0.0
    micro_f1 = 2 * micro_p * micro_r / (micro_p + micro_r) if (micro_p + micro_r) else 0.0
    return {
        "n_samples": int(y_true.shape[0]),
        "subset_accuracy": float((y_true == y_pred).all(axis=1).mean()) if len(y_true) else 0.0,
        "micro_precision": float(micro_p), "micro_recall": float(micro_r), "micro_f1": float(micro_f1),
        "macro_precision": float(precision.mean()), "macro_recall": float(recall.mean()),
        "macro_f1": float(f1.mean()),
        "per_label": {label: {"precision": float(precision[i]), "recall": float(recall[i]), "f1": float(f1[i]),
                              "support": int(y_true[:, i].sum())} for i, label in enumerate(labels)},
    }


def format_confusion_matrix(matrix: Sequence[Sequence[int]], labels: Sequence[str]) -> str:
    width = max(len(label) for label in labels) + 1
    header = " " * width + "".join(f"{label[:6]:>8}" for label in labels)
    rows = [f"{label:<{width}}" + "".join(f"{v:>8}" for v in row) for label, row in zip(labels, matrix)]
    return "\n".join([header, *rows])
