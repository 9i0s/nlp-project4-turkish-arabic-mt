"""Statistics used across the project: bootstrap confidence intervals, paired tests, proportions.

Why these choices
* Corpus BLEU and chrF are not averages of sentence scores, so the confidence interval is computed by
  resampling sentences (or whole documents) and recomputing the corpus score from summed sufficient
  statistics (Koehn, 2004). Document-level resampling respects the fact that sentences of one news
  story are not independent.
* Direct vs pivot are compared on the *same* resampled items (paired bootstrap). The p-value is the
  two-sided bootstrap p-value of the score difference.
* Judge verdicts are proportions: Wilson intervals for rates, an exact binomial (sign) test for
  "direct wins vs pivot wins" on decisive items.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np
from scipy.stats import binomtest, norm


@dataclass
class Interval:
    value: float
    lo: float
    hi: float

    def fmt(self, nd: int = 1) -> str:
        return f"{self.value:.{nd}f} [{self.lo:.{nd}f}, {self.hi:.{nd}f}]"

    def as_dict(self) -> dict:
        return {"value": self.value, "lo": self.lo, "hi": self.hi}


def _resample_index(n: int, groups: Sequence[str] | None, rng: np.random.Generator) -> np.ndarray:
    """Indices for one bootstrap replicate: sentences, or whole documents when `groups` is given."""
    if groups is None:
        return rng.integers(0, n, size=n)
    uniq, inverse = np.unique(np.asarray(groups), return_inverse=True)
    members = [np.flatnonzero(inverse == g) for g in range(len(uniq))]
    picks = rng.integers(0, len(uniq), size=len(uniq))
    return np.concatenate([members[p] for p in picks])


def bootstrap_stat(stats: np.ndarray, score_fn: Callable[[np.ndarray], float], n_samples: int = 1000,
                   conf: float = 0.95, groups: Sequence[str] | None = None, seed: int = 13) -> Interval:
    """CI for a corpus score computed from per-segment sufficient statistics (rows of `stats`)."""
    rng = np.random.default_rng(seed)
    point = score_fn(stats.sum(0))
    reps = np.array([score_fn(stats[_resample_index(len(stats), groups, rng)].sum(0)) for _ in range(n_samples)])
    a = (1 - conf) / 2
    return Interval(point, float(np.quantile(reps, a)), float(np.quantile(reps, 1 - a)))


def paired_bootstrap(stats_a: np.ndarray, stats_b: np.ndarray, score_fn: Callable[[np.ndarray], float],
                     n_samples: int = 1000, conf: float = 0.95, groups: Sequence[str] | None = None,
                     seed: int = 13) -> dict:
    """Score difference A - B with a CI and a two-sided bootstrap p-value, same resamples for both."""
    assert len(stats_a) == len(stats_b)
    rng = np.random.default_rng(seed)
    delta = score_fn(stats_a.sum(0)) - score_fn(stats_b.sum(0))
    diffs = np.empty(n_samples)
    for k in range(n_samples):
        idx = _resample_index(len(stats_a), groups, rng)
        diffs[k] = score_fn(stats_a[idx].sum(0)) - score_fn(stats_b[idx].sum(0))
    a = (1 - conf) / 2
    p = 2 * min((diffs <= 0).mean(), (diffs >= 0).mean())
    return {"delta": float(delta), "lo": float(np.quantile(diffs, a)), "hi": float(np.quantile(diffs, 1 - a)),
            "p_value": float(min(1.0, p)), "a_wins_share": float((diffs > 0).mean())}


def bootstrap_mean(values: Sequence[float], n_samples: int = 1000, conf: float = 0.95, seed: int = 13) -> Interval:
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return Interval(float("nan"), float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    reps = np.array([v[rng.integers(0, len(v), len(v))].mean() for _ in range(n_samples)])
    a = (1 - conf) / 2
    return Interval(float(v.mean()), float(np.quantile(reps, a)), float(np.quantile(reps, 1 - a)))


def wilson(k: int, n: int, conf: float = 0.95) -> Interval:
    """Wilson score interval for a proportion k/n."""
    if n == 0:
        return Interval(float("nan"), float("nan"), float("nan"))
    z = norm.ppf(1 - (1 - conf) / 2)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return Interval(p, float(centre - half), float(centre + half))


def sign_test(wins_a: int, wins_b: int) -> float:
    """Exact two-sided binomial test of A-wins vs B-wins (ties and 'review' excluded)."""
    n = wins_a + wins_b
    if n == 0:
        return float("nan")
    return float(binomtest(wins_a, n, 0.5).pvalue)
