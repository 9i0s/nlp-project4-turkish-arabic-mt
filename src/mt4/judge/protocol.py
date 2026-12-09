"""The judge protocol from the announcement, for any comparison of two candidate translations.

  Round 1 (blind)     system names hidden, source shown; the judge answers A, B, tie or "review".
  Round 2 (swap)      a fresh request with A and B exchanged. Keeping its choice shows no position bias.
  Round 3 (reference) the reference is revealed and the judge decides again.
  final               round-1 choice if rounds 1 and 2 agree, otherwise "review" (position bias)
  bilingual review    every conflict is flagged: rounds 1/2 disagree, final vs round 3 disagree, the
                      judge says "review", or it finds the reference itself wrong.

"Write the A/B mapping down and keep it hidden until all judgments are recorded": `seal_mapping` writes
the mapping for every item and round to a file and returns its SHA-256 before the first call. Judgment
records hold only A / B / tie / review. `unblind` joins the mapping back only after every judgment is
recorded, and checks the file against the sealed hash.
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

from ..io_utils import append_jsonl, read_jsonl
from ..stats import sign_test, wilson
from . import prompts
from .agreement import cohen_kappa

ROUNDS = ("blind", "swap", "reference")
ROUND_NAMES = {"blind": "Round 1 (blind)", "swap": "Round 2 (A/B swapped)", "reference": "Round 3 (reference shown)"}


@dataclass
class Pair:
    item_id: str
    testset: str
    direction: str
    comparison: str                     # e.g. "routes" (direct vs pivot) or "adapter" (adapter vs baseline)
    src: str
    ref: str
    candidates: dict[str, str]          # label -> text
    first: str                          # label shown as A in round 1
    second: str
    meta: dict = field(default_factory=dict)

    def shown(self, round_name: str) -> tuple[str, str]:
        return (self.second, self.first) if round_name == "swap" else (self.first, self.second)

    @property
    def uid(self) -> str:
        return f"{self.comparison}|{self.testset}|{self.direction}|{self.item_id}"


def make_pairs(item_ids, srcs, refs, cand_a, cand_b, label_a, label_b, testset, direction, comparison,
               metas=None, seed: int = 13) -> list[Pair]:
    pairs = []
    for k, item_id in enumerate(item_ids):
        rng = random.Random(f"{seed}:{comparison}:{direction}:{item_id}")
        first, second = (label_a, label_b) if rng.random() < 0.5 else (label_b, label_a)
        pairs.append(Pair(item_id, testset, direction, comparison, srcs[k], refs[k],
                          {label_a: cand_a[k], label_b: cand_b[k]}, first, second, (metas[k] if metas else {})))
    return pairs


# --------------------------------------------------------------------------- sealed A/B mapping

def seal_mapping(pairs: list[Pair], path: Path) -> str:
    """Write the A/B mapping down before any judgment; return the file's SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for p in sorted(pairs, key=lambda q: q.uid):
        rec = {"comparison": p.comparison, "testset": p.testset, "direction": p.direction, "item_id": p.item_id}
        for r in ROUNDS:
            a, b = p.shown(r)
            rec[r] = {"A": a, "B": b}
        lines.append(json.dumps(rec, ensure_ascii=False, sort_keys=True))
    data = ("\n".join(lines) + "\n").encode("utf-8")       # deterministic: seeded per item
    path.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def read_mapping(path: Path, sealed_sha256: str) -> dict[str, dict]:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sealed_sha256:
        raise SystemExit(f"{path} changed after it was sealed")
    out = {}
    for line in data.decode("utf-8").splitlines():
        if line:
            rec = json.loads(line)
            out[f"{rec['comparison']}|{rec['testset']}|{rec['direction']}|{rec['item_id']}"] = rec
    return out


# --------------------------------------------------------------------------- judging (blind to labels)

def _key(judge: str, round_name: str, pair: Pair) -> str:
    a, b = pair.shown(round_name)
    h = hashlib.sha1("\x1f".join([pair.src, pair.ref, pair.candidates[a], pair.candidates[b]]).encode()).hexdigest()[:12]
    return f"{judge}|{round_name}|{pair.uid}|{h}"


def run(pairs: list[Pair], backend, src_name: str, tgt_name: str, cache: Path, workers: int = 4,
        rounds=ROUNDS, compact: bool = False, log=print) -> dict[str, dict]:
    """Judge every (pair, round) not yet in the cache. Records hold A/B verdicts only, no labels."""
    done = {r["key"]: r for r in read_jsonl(cache)} if cache.exists() else {}
    todo = [(_key(backend.name, r, p), r, p) for p in pairs for r in rounds]
    todo = [t for t in todo if t[0] not in done]

    def work(job):
        k, r, p = job
        a_label, b_label = p.shown(r)
        a, b = p.candidates[a_label], p.candidates[b_label]
        t0 = time.time()
        if a.strip() == b.strip():
            out = {"verdict": "tie", "rationale": "identical candidates (no call)", "needs_more_context": False,
                   "reference_conflict": False, "_usage": {}}
        elif hasattr(backend, "judge_pair"):          # decision models (Jev) take the fields, not a prompt
            out = backend.judge_pair(src_name, tgt_name, p.src, a, b, p.ref if r == "reference" else None)
        else:
            system, user = prompts.build(src_name, tgt_name, p.src, a, b,
                                         reference=p.ref if r == "reference" else None, compact=compact)
            out = backend.judge(system, user, with_reference=(r == "reference"), compact=compact)
        return {"key": k, "judge": backend.name, "round": r, "comparison": p.comparison, "testset": p.testset,
                "direction": p.direction, "item_id": p.item_id, "seconds": round(time.time() - t0, 2),
                **{k2: v for k2, v in out.items()}}

    if todo:
        log(f"  judging {len(todo)} calls with {backend.name} ({workers} workers)")
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(work, job) for job in todo]
        for n, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            append_jsonl(cache, rec)
            done[rec["key"]] = rec
            if n % 25 == 0 or n == len(todo):
                rate = (time.time() - t0) / n
                log(f"    {n}/{len(todo)} calls, {rate:.1f}s per call, ~{rate * (len(todo) - n) / 60:.0f} min left")
    return done


# --------------------------------------------------------------------------- unblinding

def unblind(pairs: list[Pair], records: dict[str, dict], mapping: dict[str, dict], judge: str) -> list[dict]:
    """After all judgments are recorded: map A/B back to labels and apply the decision rule."""
    rows = []
    for p in pairs:
        recs = {r: records.get(_key(judge, r, p)) for r in ROUNDS}
        if not all(recs.values()):
            continue
        m = mapping[p.uid]
        lab = {r: {"A": m[r]["A"], "B": m[r]["B"]}.get(recs[r]["verdict"], recs[r]["verdict"]) for r in ROUNDS}
        labels = set(p.candidates)
        consistent = lab["blind"] == lab["swap"]
        final = lab["blind"] if consistent else "review"
        conflict = final in labels and lab["reference"] in labels and lab["reference"] != final
        ref_conflict = bool(recs["reference"].get("reference_conflict"))
        needs_context = any(bool(recs[r].get("needs_more_context")) for r in ROUNDS)
        errors = {}
        for r in ("blind",):
            errors[m[r]["A"]] = recs[r].get("errors_a", [])
            errors[m[r]["B"]] = recs[r].get("errors_b", [])
        rows.append({
            "item_id": p.item_id, "comparison": p.comparison, "testset": p.testset, "direction": p.direction,
            "judge": judge, "round1": lab["blind"], "round2": lab["swap"], "round3": lab["reference"],
            "consistent": consistent, "final": final, "conflict": conflict, "reference_conflict": ref_conflict,
            "needs_context": needs_context,
            "bilingual_review": final == "review" or conflict or ref_conflict or lab["reference"] == "review",
            "context_needed_gold": bool(p.meta.get("context_needed")) if p.meta else None,
            "category": p.meta.get("category") if p.meta else None,
            "rationale_round1": recs["blind"].get("rationale", ""),
            "rationale_round3": recs["reference"].get("rationale", ""),
            "participants": recs["blind"].get("participants", []), "actions": recs["blind"].get("actions", []),
            "details": recs["blind"].get("details", []), "errors": errors,
            "judge_errors": [recs[r]["_error"] for r in ROUNDS if recs[r].get("_error")],
            "tokens": sum(recs[r].get("_usage", {}).get("input_tokens", 0) + recs[r].get("_usage", {}).get("output_tokens", 0)
                          for r in ROUNDS),
        })
    return rows


def summarise(rows: list[dict], label_a: str, label_b: str) -> dict:
    n = len(rows)
    if not n:
        return {"n": 0}
    count = lambda lab: sum(r["final"] == lab for r in rows)  # noqa: E731
    wa, wb, ties, review = count(label_a), count(label_b), count("tie"), count("review")
    out = {
        "n": n, "labels": [label_a, label_b],
        f"{label_a}_wins": wa, f"{label_b}_wins": wb, "ties": ties, "review": review,
        f"{label_a}_win_rate": wilson(wa, n).as_dict(), f"{label_b}_win_rate": wilson(wb, n).as_dict(),
        "tie_rate": wilson(ties, n).as_dict(), "review_rate": wilson(review, n).as_dict(),
        f"decisive_share_for_{label_a}": (wa / (wa + wb)) if wa + wb else None,
        "sign_test_p": sign_test(wa, wb),
        "position_consistency": sum(r["consistent"] for r in rows) / n,
        "kappa_round1_vs_round2": cohen_kappa([r["round1"] for r in rows], [r["round2"] for r in rows]),
        "kappa_final_vs_round3": cohen_kappa([r["final"] for r in rows], [r["round3"] for r in rows]),
        "conflict_rate": sum(r["conflict"] for r in rows) / n,
        "reference_conflict_rate": sum(r["reference_conflict"] for r in rows) / n,
        "bilingual_review_queue": sum(r["bilingual_review"] for r in rows),
        "judge_errors": sum(bool(r["judge_errors"]) for r in rows),
        "tokens": sum(r["tokens"] for r in rows),
    }
    gold = [r for r in rows if r.get("context_needed_gold") is not None]
    if gold:
        amb = [r for r in gold if r["context_needed_gold"]]
        clear = [r for r in gold if not r["context_needed_gold"]]
        flagged = lambda r: r["final"] == "review" or r["needs_context"]  # noqa: E731
        out["review_recall_on_ambiguous"] = (sum(flagged(r) for r in amb) / len(amb)) if amb else None
        out["review_rate_on_clear"] = (sum(flagged(r) for r in clear) / len(clear)) if clear else None
    return out
