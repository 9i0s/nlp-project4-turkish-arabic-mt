"""Reference-based metrics: BLEU (the floor the professor set), chrF++ and optional spBLEU / COMET.

BLEU counts shared word n-grams, so it punishes Arabic and Turkish twice: rich morphology turns one
English word into many surface forms, and clitics glue words together (Arabic "وبالمدرسة" = "and in
the school"). chrF++ works on character n-grams (+ word bigrams) and is more forgiving of correct
words with a different suffix, which is why it is reported next to BLEU. Neither metric can see a
reversed role (the museum-loan example), which is what the LLM judge is for.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Sequence

import numpy as np
from sacrebleu.metrics import BLEU, CHRF

from .stats import Interval, bootstrap_stat, paired_bootstrap


@lru_cache(maxsize=None)
def _metric(name: str):
    if name == "bleu":
        return BLEU()
    if name == "spbleu":
        return BLEU(tokenize="flores200")      # SentencePiece BLEU used by NLLB; downloads its SPM model
    if name == "chrf":
        return CHRF(word_order=2)              # chrF++
    raise ValueError(name)


def _streams(refs: Sequence[Sequence[str]] | Sequence[str]) -> list[list[str]]:
    """Accept one reference per segment or several; return sacrebleu reference *streams*."""
    if refs and isinstance(refs[0], str):
        return [list(refs)]
    width = max(len(r) for r in refs)
    return [[r[k] if k < len(r) else r[0] for r in refs] for k in range(width)]


def segment_stats(name: str, hyps: Sequence[str], refs) -> np.ndarray:
    metric = _metric(name)
    return np.asarray(metric._extract_corpus_statistics(list(hyps), _streams(refs)), dtype=np.int64)


def score_from_stats(name: str, summed: np.ndarray) -> float:
    return float(_metric(name)._compute_score_from_stats(list(summed)).score)


def corpus_score(name: str, hyps: Sequence[str], refs) -> float:
    return score_from_stats(name, segment_stats(name, hyps, refs).sum(0))


def score_with_ci(name: str, hyps, refs, n_samples=1000, conf=0.95, groups=None, seed=13) -> Interval:
    stats = segment_stats(name, hyps, refs)
    return bootstrap_stat(stats, lambda s: score_from_stats(name, s), n_samples, conf, groups, seed)


def compare(name: str, hyps_a, hyps_b, refs, n_samples=1000, conf=0.95, groups=None, seed=13) -> dict:
    sa, sb = segment_stats(name, hyps_a, refs), segment_stats(name, hyps_b, refs)
    return paired_bootstrap(sa, sb, lambda s: score_from_stats(name, s), n_samples, conf, groups, seed)


def available(name: str) -> bool:
    try:
        corpus_score(name, ["test"], ["test"])
        return True
    except Exception:
        return False


def sentence_chrf(hyps: Sequence[str], refs: Sequence[str]) -> list[float]:
    m = CHRF(word_order=2)
    return [m.sentence_score(h, [r]).score for h, r in zip(hyps, refs)]


def comet_scores(srcs, hyps, refs, model_name="Unbabel/wmt22-comet-da", batch_size=16) -> list[float]:
    """Optional neural metric (needs `pip install unbabel-comet`; downloads ~2.3 GB)."""
    from comet import download_model, load_from_checkpoint

    model = load_from_checkpoint(download_model(model_name))
    data = [{"src": s, "mt": h, "ref": r} for s, h, r in zip(srcs, hyps, refs)]
    out = model.predict(data, batch_size=batch_size, gpus=0, progress_bar=False)
    return [float(x) for x in out.scores]
