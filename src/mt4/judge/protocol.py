"""Run the three-pass protocol over (direct, pivot) pairs and aggregate the verdicts.

Per item:
  blind     A/B order drawn at random (seeded by item id)            -> verdict mapped to a route
  swap      the same item with A and B exchanged, separate request  -> must name the same route
  reference the reference is shown                                   -> re-check
  final     = blind verdict if blind and swap agree, else "review" (position bias)
  conflict  = final and reference pass name different routes         -> bilingual review queue
"""
from __future__ import annotations

import hashlib
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

from ..io_utils import append_jsonl, read_jsonl
from ..stats import sign_test, wilson
from . import prompts
from .agreement import cohen_kappa

PASSES = ("blind", "swap", "reference")


@dataclass
class Pair:
    item_id: str
    testset: str
    direction: str
    system: str
    src: str
    ref: str
    candidates: dict[str, str]          # route -> text
    first: str                          # route shown as A in the blind pass
    second: str
    meta: dict = field(default_factory=dict)

    def shown(self, pass_name: str) -> tuple[str, str]:
        return (self.second, self.first) if pass_name == "swap" else (self.first, self.second)


def make_pairs(item_ids, srcs, refs, cand_a: list[str], cand_b: list[str], route_a: str, route_b: str,
               testset: str, direction: str, system: str, metas=None, seed: int = 13) -> list[Pair]:
    pairs = []
    for k, item_id in enumerate(item_ids):
        rng = random.Random(f"{seed}:{system}:{item_id}")
        first, second = (route_a, route_b) if rng.random() < 0.5 else (route_b, route_a)
        pairs.append(Pair(item_id, testset, direction, system, srcs[k], refs[k],
                          {route_a: cand_a[k], route_b: cand_b[k]}, first, second,
                          (metas[k] if metas else {})))
    return pairs


def _key(judge: str, pass_name: str, pair: Pair) -> str:
    h = hashlib.sha1(("\x1f".join([pair.src, pair.ref, *[pair.candidates[r] for r in sorted(pair.candidates)]]))
                     .encode()).hexdigest()[:12]
    return f"{judge}|{pass_name}|{pair.system}|{pair.testset}|{pair.direction}|{pair.item_id}|{h}"


def run(pairs: list[Pair], backend, src_name: str, tgt_name: str, cache: Path, workers: int = 4,
        passes=PASSES) -> dict[str, dict]:
    """Call the judge for every (pair, pass) not already in the cache file. Returns key -> record."""
    done = {r["key"]: r for r in read_jsonl(cache)} if cache.exists() else {}
    todo = []
    for p in pairs:
        for ps in passes:
            k = _key(backend.name, ps, p)
            if k not in done:
                todo.append((k, ps, p))

    def work(job):
        k, ps, p = job
        a_route, b_route = p.shown(ps)
        if p.candidates[a_route].strip() == p.candidates[b_route].strip():
            # identical outputs: a tie by definition, no API call (saves cost, removes judge noise)
            out = {"verdict": "tie", "rationale": "identical candidates", "needs_more_context": False,
                   "confidence": "high", "reference_conflict": False, "_usage": {}}
        else:
            system, user = prompts.build(src_name, tgt_name, p.src, p.candidates[a_route], p.candidates[b_route],
                                         reference=p.ref if ps == "reference" else None)
            out = backend.judge(system, user, with_reference=(ps == "reference"))
        verdict = out.get("verdict", "review")
        route = {"A": a_route, "B": b_route}.get(verdict, verdict)     # tie / review stay as they are
        return {"key": k, "judge": backend.name, "pass": ps, "item_id": p.item_id, "system": p.system,
                "testset": p.testset, "direction": p.direction, "shown_a": a_route, "shown_b": b_route,
                "verdict": verdict, "route_verdict": route, **{k2: v for k2, v in out.items() if k2 != "verdict"}}

    if todo:
        print(f"  judging {len(todo)} calls with {backend.name} ({workers} workers)")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(work, job) for job in todo]
        for n, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            append_jsonl(cache, rec)
            done[rec["key"]] = rec
            if n % 50 == 0:
                print(f"    {n}/{len(todo)}")
    return done


def aggregate(pairs: list[Pair], records: dict[str, dict], judge: str) -> list[dict]:
    rows = []
    for p in pairs:
        r = {ps: records.get(_key(judge, ps, p)) for ps in PASSES}
        if not all(r.values()):
            continue
        v1, v2, v3 = (r[ps]["route_verdict"] for ps in PASSES)
        consistent = v1 == v2
        final = v1 if consistent else "review"
        routes = set(p.candidates)
        conflict = final in routes and v3 in routes and v3 != final
        ref_conflict = bool(r["reference"].get("reference_conflict"))
        needs_context = any(bool(r[ps].get("needs_more_context")) for ps in PASSES)
        rows.append({
            "item_id": p.item_id, "system": p.system, "testset": p.testset, "direction": p.direction,
            "judge": judge, "blind": v1, "swap": v2, "reference": v3, "consistent": consistent, "final": final,
            "conflict": conflict, "reference_conflict": ref_conflict, "needs_context": needs_context,
            "bilingual_review": final == "review" or conflict or ref_conflict,
            "context_needed_gold": bool(p.meta.get("context_needed")) if p.meta else None,
            "category": p.meta.get("category") if p.meta else None,
            "rationale_blind": r["blind"].get("rationale", ""), "rationale_reference": r["reference"].get("rationale", ""),
            "participants": r["blind"].get("participants", []), "actions": r["blind"].get("actions", []),
            "details": r["blind"].get("details", []),
            "errors": {p.shown("blind")[0]: r["blind"].get("errors_a", []), p.shown("blind")[1]: r["blind"].get("errors_b", [])},
            "tokens": sum(r[ps].get("_usage", {}).get("input_tokens", 0) + r[ps].get("_usage", {}).get("output_tokens", 0)
                          for ps in PASSES),
        })
    return rows


def summarise(rows: list[dict], route_a: str = "direct", route_b: str = "pivot") -> dict:
    n = len(rows)
    if not n:
        return {"n": 0}
    count = lambda lab: sum(r["final"] == lab for r in rows)  # noqa: E731
    wa, wb, ties, review = count(route_a), count(route_b), count("tie"), count("review")
    unswap = [(r["blind"], r["swap"]) for r in rows]
    out = {
        "n": n,
        f"{route_a}_wins": wa, f"{route_b}_wins": wb, "ties": ties, "review": review,
        f"{route_a}_win_rate": wilson(wa, n).as_dict(), f"{route_b}_win_rate": wilson(wb, n).as_dict(),
        "tie_rate": wilson(ties, n).as_dict(), "review_rate": wilson(review, n).as_dict(),
        "decisive_share_for_" + route_a: (wa / (wa + wb)) if wa + wb else None,
        "sign_test_p": sign_test(wa, wb),
        "position_consistency": sum(r["consistent"] for r in rows) / n,
        "kappa_blind_vs_swap": cohen_kappa([a for a, _ in unswap], [b for _, b in unswap]),
        "kappa_final_vs_reference": cohen_kappa([r["final"] for r in rows], [r["reference"] for r in rows]),
        "conflict_rate": sum(r["conflict"] for r in rows) / n,
        "reference_conflict_rate": sum(r["reference_conflict"] for r in rows) / n,
        "bilingual_review_queue": sum(r["bilingual_review"] for r in rows),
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


# --------------------------------------------------------------------------- JEV cascade (bonus)

def jev_cascade(pairs: list[Pair], jev, llm_rows: dict[str, dict], src_name: str, tgt_name: str,
                threshold: float, cache: Path) -> list[dict]:
    """JEV judges both orders; probabilities are averaged per route. If the top probability is below
    the threshold the item is escalated to the LLM judge's final verdict (or to review)."""
    done = {r["item_id"] + r["system"] + r["direction"]: r for r in read_jsonl(cache)} if cache.exists() else {}
    instructions, criteria = prompts.jev_question(src_name, tgt_name)
    out = []
    for p in pairs:
        key = p.item_id + p.system + p.direction
        if key not in done:
            probs = {r: 0.0 for r in p.candidates} | {"tie": 0.0}
            for ps in ("blind", "swap"):
                a_route, b_route = p.shown(ps)
                state = prompts.jev_state(src_name, tgt_name, p.src, p.candidates[a_route], p.candidates[b_route])
                ans = jev.choice(state, instructions, criteria)
                for label, pr in ans["probabilities"].items():
                    route = {"A": a_route, "B": b_route}.get(label, label)
                    probs[route] = probs.get(route, 0.0) + pr / 2
            done[key] = {"item_id": p.item_id, "system": p.system, "direction": p.direction, "probabilities": probs}
            append_jsonl(cache, done[key])
        probs = done[key]["probabilities"]
        top = max(probs, key=probs.get)
        q = probs[top]
        llm = llm_rows.get(p.item_id)
        accepted = q >= threshold
        out.append({"item_id": p.item_id, "jev": top, "jev_confidence": q, "accepted": accepted,
                    "cascade": top if accepted else (llm["final"] if llm else "review"),
                    "llm_final": llm["final"] if llm else None})
    return out
