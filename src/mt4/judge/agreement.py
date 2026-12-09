"""Agreement statistics: Cohen's kappa (two raters), Fleiss' kappa (a council), confusion matrices.

The professor: "We have a disagreement metric called Kappa, Cohen's Kappa. You also need to include it
whenever you are doing an LLM judge." Kappa corrects raw agreement for the agreement expected by
chance from each rater's label distribution: kappa = (p_o - p_e) / (1 - p_e).
"""
from __future__ import annotations

from collections import Counter
from typing import Hashable, Sequence

import numpy as np


def percent_agreement(a: Sequence[Hashable], b: Sequence[Hashable]) -> float:
    assert len(a) == len(b)
    return float(np.mean([x == y for x, y in zip(a, b)])) if a else float("nan")


def cohen_kappa(a: Sequence[Hashable], b: Sequence[Hashable]) -> float:
    assert len(a) == len(b)
    n = len(a)
    if n == 0:
        return float("nan")
    p_o = percent_agreement(a, b)
    ca, cb = Counter(a), Counter(b)
    p_e = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    if p_e == 1.0:
        return 1.0 if p_o == 1.0 else 0.0
    return float((p_o - p_e) / (1 - p_e))


def cohen_kappa_ci(a, b, n_samples: int = 1000, conf: float = 0.95, seed: int = 13) -> tuple[float, float, float]:
    a, b = list(a), list(b)
    k = cohen_kappa(a, b)
    if len(a) < 2:
        return k, float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    reps = []
    for _ in range(n_samples):
        idx = rng.integers(0, len(a), len(a))
        reps.append(cohen_kappa([a[i] for i in idx], [b[i] for i in idx]))
    alpha = (1 - conf) / 2
    reps = np.asarray(reps)
    reps = reps[~np.isnan(reps)]
    return k, float(np.quantile(reps, alpha)), float(np.quantile(reps, 1 - alpha))


def fleiss_kappa(ratings: Sequence[Sequence[Hashable]]) -> float:
    """ratings[i] = labels given to item i by every rater (same number of raters per item)."""
    if not ratings:
        return float("nan")
    cats = sorted({x for row in ratings for x in row}, key=str)
    m = len(ratings[0])
    counts = np.array([[row.count(c) for c in cats] for row in ratings], dtype=float)
    n_items = counts.shape[0]
    p_j = counts.sum(0) / (n_items * m)
    p_i = ((counts ** 2).sum(1) - m) / (m * (m - 1))
    p_bar, p_e = p_i.mean(), (p_j ** 2).sum()
    if p_e == 1.0:
        return 1.0
    return float((p_bar - p_e) / (1 - p_e))


def confusion(a: Sequence[Hashable], b: Sequence[Hashable], labels: Sequence[Hashable]) -> list[list[int]]:
    idx = {lab: i for i, lab in enumerate(labels)}
    m = [[0] * len(labels) for _ in labels]
    for x, y in zip(a, b):
        if x in idx and y in idx:
            m[idx[x]][idx[y]] += 1
    return m


def interpret(k: float) -> str:
    """Landis & Koch (1977) bands, the usual reading of kappa."""
    if k != k:
        return "n/a"
    for bound, word in [(0.0, "poor"), (0.2, "slight"), (0.4, "fair"), (0.6, "moderate"), (0.8, "substantial")]:
        if k <= bound:
            return word
    return "almost perfect"
