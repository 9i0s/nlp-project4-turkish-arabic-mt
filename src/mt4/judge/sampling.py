"""Which held-out items the judge and the bilingual reviewer see.

One seeded shuffle of the NTREX test set per direction. Its first `calibration_size` items form the
calibration set labelled by the bilingual reviewer; the judge always includes them, so judge-vs-human
kappa can be computed on exactly the same items.
"""
from __future__ import annotations

import random

from ..config import Direction


def shuffled_ids(ids: list[str], direction: Direction, seed: int) -> list[str]:
    order = list(ids)
    random.Random(f"{seed}:{direction.key}").shuffle(order)
    return order


def calibration_ids(cfg: dict, ids: list[str], direction: Direction) -> list[str]:
    return shuffled_ids(ids, direction, cfg["project"]["seed"])[: int(cfg["data"]["calibration_size"])]


def judge_ids(cfg: dict, ids: list[str], direction: Direction, max_items: int) -> list[str]:
    order = shuffled_ids(ids, direction, cfg["project"]["seed"])
    k = max(int(cfg["data"]["calibration_size"]), max_items) if max_items else len(order)
    return order[:k]
