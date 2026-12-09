"""Held-out test data.

* NTREX-128 (Federmann et al., 2022): 1,997 English news sentences (WMT19 newstest) professionally
  translated into 128 languages. Multi-way parallel, so every route is scored against the same
  references, and the original English lets us check the pivot's first leg. CC BY-SA 4.0.
  Caveat: Turkish and Arabic are *both* translations of the English original, which tends to favour
  the English pivot on reference-based metrics (the analysis reports this explicitly).
* Challenge sets (data/challenge/*.jsonl): our own source-original sentences, written to probe the
  failure types from the lecture (role swaps, gender-neutral pronouns, word senses that need context,
  names that are common words, idioms, numbers and dates, negation and modality).
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .config import ROOT, Direction
from .io_utils import read_jsonl, read_lines, write_lines

RAW_DIR = ROOT / "data" / "ntrex" / "raw"
TESTSET_DIR = ROOT / "data" / "testsets"


@dataclass
class TestSet:
    name: str
    direction: Direction
    src: list[str]
    ref: list[str]
    eng: list[str] | None = None            # English original (NTREX) or gloss (challenge), to check leg 1
    ids: list[str] = field(default_factory=list)
    docs: list[str] | None = None           # document ids for document-level bootstrap
    meta: list[dict] | None = None          # per-item metadata (challenge sets)

    def __len__(self) -> int:
        return len(self.src)

    def slice(self, start: int, end: int) -> "TestSet":
        cut = lambda xs: None if xs is None else xs[start:end]  # noqa: E731
        return TestSet(self.name, self.direction, self.src[start:end], self.ref[start:end], cut(self.eng),
                       self.ids[start:end], cut(self.docs), cut(self.meta))

    def head(self, n: int) -> "TestSet":
        return self if not n or n >= len(self) else self.slice(0, n)

    def shard(self, i: int, n: int) -> "TestSet":
        """Contiguous shard i of n (1-based), used to spread one test set over parallel runners."""
        size = -(-len(self) // n)
        return self.slice((i - 1) * size, min(i * size, len(self)))


# --------------------------------------------------------------------------- download / build

def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return
    with urllib.request.urlopen(url, timeout=120) as r, open(dest, "wb") as f:
        f.write(r.read())


def download_ntrex(cfg: dict) -> None:
    base = cfg["data"]["ntrex_base_url"].rstrip("/")
    codes = {cfg["languages"][code]["ntrex"] for code in cfg["languages"]}
    for c in sorted(codes):
        name = "newstest2019-src.eng.txt" if c == "eng" else f"newstest2019-ref.{c}.txt"
        _download(f"{base}/NTREX-128/{name}", RAW_DIR / name)
    _download(f"{base}/DOCUMENT_IDS.tsv", RAW_DIR / "DOCUMENT_IDS.tsv")


def _ntrex_raw(cfg: dict, code: str) -> list[str]:
    c = cfg["languages"][code]["ntrex"]
    name = "newstest2019-src.eng.txt" if c == "eng" else f"newstest2019-ref.{c}.txt"
    return read_lines(RAW_DIR / name)


def build_testsets(cfg: dict) -> dict[str, int]:
    """Write data/testsets/{ntrex,ntrex_dev}/<lang>.txt and challenge files. Returns sizes."""
    download_ntrex(cfg)
    dev = int(cfg["data"]["dev_size"])
    docs = [line.split("\t")[0] for line in read_lines(RAW_DIR / "DOCUMENT_IDS.tsv")]
    sizes = {}
    for code in cfg["languages"]:
        lines = _ntrex_raw(cfg, code)
        assert len(lines) == len(docs), f"{code}: {len(lines)} lines vs {len(docs)} doc ids"
        write_lines(TESTSET_DIR / "ntrex_dev" / f"{code}.txt", lines[:dev])
        write_lines(TESTSET_DIR / "ntrex" / f"{code}.txt", lines[dev:])
    write_lines(TESTSET_DIR / "ntrex_dev" / "docs.txt", docs[:dev])
    write_lines(TESTSET_DIR / "ntrex" / "docs.txt", docs[dev:])
    sizes["ntrex_dev"], sizes["ntrex"] = dev, len(docs) - dev
    for d in cfg["directions"]:
        direction = Direction(d["src"], d["tgt"])
        items = load_challenge_items(cfg, direction)
        sizes[f"challenge:{direction.key}"] = len(items)
    return sizes


# --------------------------------------------------------------------------- challenge sets

def challenge_file(cfg: dict, direction: Direction) -> Path:
    s = cfg["languages"][direction.src]["iso"]
    t = cfg["languages"][direction.tgt]["iso"]
    return ROOT / cfg["data"]["challenge_dir"] / f"{s}-{t}.jsonl"


def load_challenge_items(cfg: dict, direction: Direction) -> list[dict]:
    path = challenge_file(cfg, direction)
    if not path.exists():
        return []
    items = read_jsonl(path)
    for it in items:
        if isinstance(it.get("ref"), str):
            it["ref"] = [it["ref"]]          # every item may list several acceptable references
    return items


# --------------------------------------------------------------------------- loading

def load_testset(cfg: dict, name: str, direction: Direction) -> TestSet:
    if name in ("ntrex", "ntrex_dev"):
        folder = TESTSET_DIR / name
        if not (folder / f"{direction.src}.txt").exists():
            build_testsets(cfg)
        src = read_lines(folder / f"{direction.src}.txt")
        ref = read_lines(folder / f"{direction.tgt}.txt")
        eng = read_lines(folder / f"{cfg['pivot']}.txt")
        docs = read_lines(folder / "docs.txt")
        offset = 0 if name == "ntrex_dev" else int(cfg["data"]["dev_size"])
        ids = [f"{name}-{offset + i + 1:04d}" for i in range(len(src))]
        return TestSet(name, direction, src, ref, eng, ids, docs)
    if name == "challenge":
        items = load_challenge_items(cfg, direction)
        return TestSet(
            name, direction,
            src=[it["src"] for it in items],
            ref=[it["ref"][0] for it in items],
            eng=[it.get("en", "") for it in items],
            ids=[it["id"] for it in items],
            docs=None,
            meta=items,
        )
    raise ValueError(f"unknown test set {name!r}")


def available_testsets(cfg: dict, direction: Direction) -> list[str]:
    names = ["ntrex", "ntrex_dev"]
    if challenge_file(cfg, direction).exists():
        names.append("challenge")
    return names


# --------------------------------------------------------------------------- frozen held-out items
# Announcement: "Freeze the held-out items before you look at any output. Run both routes on the same
# items." scripts/freeze_testset.py writes the manifest once; every translation run verifies it.

FROZEN_TESTSETS = ("ntrex", "challenge")


def testset_digest(ts: TestSet) -> str:
    h = hashlib.sha256()
    for k in range(len(ts)):
        item = ts.meta[k] if ts.meta else {"src": ts.src[k], "ref": ts.ref[k]}
        h.update((ts.ids[k] + "\t" + json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8"))
    return h.hexdigest()


def frozen_entries(cfg: dict) -> dict:
    out = {}
    for d in cfg["directions"]:
        direction = Direction(d["src"], d["tgt"])
        for name in FROZEN_TESTSETS:
            ts = load_testset(cfg, name, direction)
            if len(ts):
                out[f"{name}:{direction.key}"] = {"n": len(ts), "first_id": ts.ids[0], "last_id": ts.ids[-1],
                                                  "sha256": testset_digest(ts)}
    return out


def manifest_path(cfg: dict) -> Path:
    return ROOT / cfg["data"].get("frozen_manifest", "data/frozen/MANIFEST.json")


def manifest_digest(cfg: dict) -> str | None:
    p = manifest_path(cfg)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def verify_frozen(cfg: dict) -> dict:
    """Stop if the held-out items differ from the frozen manifest."""
    p = manifest_path(cfg)
    if not p.exists():
        raise SystemExit("The held-out items are not frozen yet: run scripts/freeze_testset.py first.")
    manifest = json.loads(p.read_text(encoding="utf-8"))
    now = frozen_entries(cfg)
    for key, entry in manifest["testsets"].items():
        if now.get(key, {}).get("sha256") != entry["sha256"]:
            raise SystemExit(f"Frozen held-out items changed: {key}. Restore them or re-freeze with a documented reason.")
    return manifest
