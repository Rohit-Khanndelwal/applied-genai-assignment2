from __future__ import annotations

from collections import Counter
from typing import Iterable


def field_accuracy(actual: dict, expected: dict) -> float:
    keys = set(expected)
    if not keys:
        return 1.0
    return sum(actual.get(k) == expected[k] for k in keys) / len(keys)


def exact_match(actual: dict, expected: dict) -> float:
    return 1.0 if actual == expected else 0.0


def macro_f1(y_true: Iterable[str], y_pred: Iterable[str]) -> float:
    labels = sorted(set(y_true) | set(y_pred))
    if not labels:
        return 1.0
    scores = []
    for label in labels:
        tp = sum(t == label and p == label for t, p in zip(y_true, y_pred))
        fp = sum(t != label and p == label for t, p in zip(y_true, y_pred))
        fn = sum(t == label and p != label for t, p in zip(y_true, y_pred))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        scores.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return sum(scores) / len(scores)
