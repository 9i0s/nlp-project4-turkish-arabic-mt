"""Configuration loading and small path helpers shared by every script."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_config(path: str | os.PathLike | None = None) -> dict[str, Any]:
    path = Path(path) if path else ROOT / "config.yaml"
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@dataclass(frozen=True)
class Direction:
    src: str
    tgt: str

    @property
    def key(self) -> str:
        return f"{self.src}-{self.tgt}"

    @property
    def short(self) -> str:
        return f"{self.src.split('_')[0]}-{self.tgt.split('_')[0]}"

    @classmethod
    def parse(cls, key: str) -> "Direction":
        src, tgt = key.split("-", 1)
        return cls(src, tgt)


def directions(cfg: dict) -> list[Direction]:
    return [Direction(d["src"], d["tgt"]) for d in cfg["directions"]]


def lang_name(cfg: dict, code: str) -> str:
    return cfg["languages"][code]["name"]


def results_dir() -> Path:
    return ROOT / "results"


def translation_path(system: str, testset: str, direction: Direction, route: str) -> Path:
    """results/translations/<system>/<testset>/<src>-<tgt>/<route>.txt"""
    return results_dir() / "translations" / system / testset / direction.key / f"{route}.txt"
