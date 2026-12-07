from __future__ import annotations

from collections import Counter
import re
from typing import Iterable


def field_accuracy(actual: dict, expected: dict) -> float:
    keys = set(expected)
    if not keys:
        return 1.0
    return sum(actual.get(k) == expected[k] for k in keys) / len(keys)


def exact_match(actual: dict, expected: dict) -> float:
    return 1.0 if actual == expected else 0.0


def rouge_l_f1(actual: str | list[str] | None, expected: str | list[str] | None) -> float:
    def tokens(value: str | list[str] | None) -> list[str]:
        if value is None:
            return []
        text = " ".join(str(v) for v in value) if isinstance(value, list) else str(value)
        return re.findall(r"\w+", text.casefold())

    actual_tokens = tokens(actual)
    expected_tokens = tokens(expected)
    if not actual_tokens or not expected_tokens:
        return 1.0 if actual_tokens == expected_tokens else 0.0
    previous = [0] * (len(expected_tokens) + 1)
    for actual_token in actual_tokens:
        current = [0]
        for index, expected_token in enumerate(expected_tokens, start=1):
            current.append(
                previous[index - 1] + 1
                if actual_token == expected_token
                else max(previous[index], current[index - 1])
            )
        previous = current
    lcs = previous[-1]
    if lcs == 0:  # no shared tokens: precision = recall = 0
        return 0.0
    precision = lcs / len(actual_tokens)
    recall = lcs / len(expected_tokens)
    return 2 * precision * recall / (precision + recall)


def macro_f1(y_true: Iterable[str], y_pred: Iterable[str]) -> float:
    y_true = list(y_true)
    y_pred = list(y_pred)
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same number of items")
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
