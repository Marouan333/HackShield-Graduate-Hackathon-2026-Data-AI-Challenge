"""Plain metric functions. No dependency, so each one is tested on tiny known inputs."""

import math


def accuracy(actual: list, predicted: list) -> float | None:
    if not actual:
        return None
    return sum(a == p for a, p in zip(actual, predicted, strict=True)) / len(actual)


def confusion(actual: list, predicted: list, labels: list) -> dict:
    """Rows are the true label, columns the predicted one."""
    matrix = {row: {col: 0 for col in labels} for row in labels}
    for a, p in zip(actual, predicted, strict=True):
        matrix[a][p] += 1
    return matrix


def precision_recall_f1(actual: list[bool], predicted: list[bool]) -> dict:
    pairs = list(zip(actual, predicted, strict=True))
    tp = sum(a and p for a, p in pairs)
    fp = sum(p and not a for a, p in pairs)
    fn = sum(a and not p for a, p in pairs)
    tn = len(pairs) - tp - fp - fn
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else None
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def percentile(values: list[float], p: float) -> float:
    """Nearest-rank percentile: the smallest value with at least p% of values at or below it."""
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]
