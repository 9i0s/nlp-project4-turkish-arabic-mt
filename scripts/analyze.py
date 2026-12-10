"""Automatic error analysis of every output + challenge-set fact checks + which pivot step erred.

    python scripts/analyze.py          # writes results/analysis.json

The pivot saves its English string (announcement: "so you can see which step made an error"). For every
challenge item the pivot fails, we look at that English: if the fact is already wrong there (a name
read as a word, a number lost, or English far from the gloss), step 1 (source -> English) made the
error; otherwise step 2 (English -> target) did. On NTREX, pivot-minus-direct chrF++ is reported by
the quality of the English (sentence chrF++ against the NTREX English original).
"""
from collections import defaultdict

import _bootstrap  # noqa: F401
from sacrebleu.metrics import CHRF

from mt4.analysis import FLAG_NAMES, check_item, extract_numbers, segment_flags, summarise_flags
from mt4.config import Direction, load_config, results_dir
from mt4.data import load_testset
from mt4.io_utils import read_lines, write_json

ROUTES = ["direct", "pivot"]
_CHRF = CHRF(word_order=2)


def _fold(text: str) -> str:
    table = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
    return text.translate(table).lower()


import json as _json
from pathlib import Path as _Path

_KEYS_PATH = _Path(__file__).resolve().parents[1] / "data" / "challenge" / "step_keys.json"
STEP_KEYS = _json.loads(_KEYS_PATH.read_text(encoding="utf-8"))["items"] if _KEYS_PATH.exists() else {}


def leg1_error(item: dict, english: str, src_lang: str) -> tuple[bool, str]:
    """Is the fact already wrong in the pivot's English (step 1)?"""
    folded = " " + _fold(english) + " "
    groups = item.get("names_en") or []
    if groups and not all(any(_fold(v) in folded for v in g) for g in groups):
        return True, "name read as a word in the English"
    spec = STEP_KEYS.get(item.get("id", ""))
    if spec:
        missing = [g[0] for g in spec.get("keys", []) if not any(_fold(v) in folded for v in g)]
        wrong = [w for w in spec.get("not", []) if _fold(w) in folded]
        if missing or wrong:
            return True, "English lost: " + ", ".join(missing + [f"has '{w}'" for w in wrong])
        return False, "English keeps the fact; step 2 made the error"
    gloss = item.get("en") or ""
    if gloss:
        want = extract_numbers(gloss)
        got = extract_numbers(english)
        if want and not want <= got:
            return True, "number lost in the English"
    groups = item.get("names_en") or []
    if groups and not all(any(_fold(v) in _fold(english) for v in g) for g in groups):
        return True, "name read as a word in the English"
    if gloss and _CHRF.sentence_score(english, [gloss]).score < 45:
        return True, "English far from the gloss (chrF++ < 45)"
    return False, "English keeps the fact; step 2 made the error"


def leg1_buckets(english, eng_ref, direct, pivot, ref):
    """Pivot minus direct chrF++, grouped by the quality of the English (leg 1)."""
    rows = []
    for e, er, d, p, r in zip(english, eng_ref, direct, pivot, ref):
        q = _CHRF.sentence_score(e, [er]).score
        rows.append((q, _CHRF.sentence_score(p, [r]).score - _CHRF.sentence_score(d, [r]).score))
    out = []
    for lo, hi in [(0, 40), (40, 55), (55, 70), (70, 101)]:
        sel = [g for q, g in rows if lo <= q < hi]
        if sel:
            out.append({"leg1_chrf": f"{lo}-{min(hi, 100)}", "n": len(sel), "pivot_minus_direct": sum(sel) / len(sel)})
    return out


def main():
    cfg = load_config()
    base = results_dir() / "translations"
    out = {}
    for sysdir in sorted(p for p in base.glob("*") if p.is_dir()):
        for tsdir in sorted(p for p in sysdir.glob("*") if p.is_dir()):
            for ddir in sorted(p for p in tsdir.glob("*") if p.is_dir()):
                direction = Direction.parse(ddir.name)
                ts = load_testset(cfg, tsdir.name, direction)
                script = cfg["languages"][direction.tgt]["script"]
                entry = {"routes": {}, "examples": {}, "challenge": {}}
                hyps = {r: read_lines(ddir / f"{r}.txt") for r in ROUTES if (ddir / f"{r}.txt").exists()}
                for route, h in hyps.items():
                    n = min(len(h), len(ts))
                    srcs = ts.src
                    flags = [segment_flags(srcs[i], h[i], ts.ref[i], direction.tgt, script) for i in range(n)]
                    entry["routes"][route] = summarise_flags(flags)
                    ex = {}
                    for name in FLAG_NAMES:
                        hits = [i for i, f in enumerate(flags) if f[name]][:3]
                        if hits:
                            ex[name] = [{"id": ts.ids[i], "src": srcs[i], "ref": ts.ref[i], "hyp": h[i]} for i in hits]
                    lost = [i for i, f in enumerate(flags) if f["numbers_expected"] and f["numbers_found"] < f["numbers_expected"]][:3]
                    if lost:
                        ex["numbers_lost"] = [{"id": ts.ids[i], "src": srcs[i], "ref": ts.ref[i], "hyp": h[i]} for i in lost]
                    entry["examples"][route] = ex
                    if ts.meta:
                        items = [check_item(ts.meta[i], h[i], direction.tgt) | {"hyp": h[i]} for i in range(n)]
                        by_cat = defaultdict(lambda: {"passed": 0, "checked": 0})
                        for it in items:
                            if it["checked"]:
                                by_cat[it["category"]]["checked"] += 1
                                by_cat[it["category"]]["passed"] += it["passed"]
                        checked = [it for it in items if it["checked"]]
                        entry["challenge"][route] = {
                            "pass_rate": sum(it["passed"] for it in checked) / len(checked) if checked else None,
                            "passed": sum(it["passed"] for it in checked), "checked": len(checked),
                            "by_category": dict(by_cat), "items": items}
                english = read_lines(ddir / "pivot_en.txt") if (ddir / "pivot_en.txt").exists() else None
                if ts.meta and english and "pivot" in entry["challenge"]:
                    steps = []
                    for k, it in enumerate(entry["challenge"]["pivot"]["items"]):
                        if it["checked"] and not it["passed"] and k < len(english):
                            wrong, why = leg1_error(ts.meta[k], english[k], direction.src)
                            steps.append({"id": it["id"], "category": it["category"], "step": 1 if wrong else 2,
                                          "why": why, "english": english[k]})
                    entry["pivot_error_step"] = {"failed": len(steps), "step1": sum(x["step"] == 1 for x in steps),
                                                 "step2": sum(x["step"] == 2 for x in steps), "items": steps}
                if not ts.meta and english and "direct" in hyps and "pivot" in hyps and ts.eng:
                    n = min(len(english), len(hyps["direct"]), len(hyps["pivot"]), len(ts))
                    entry["leg1_buckets"] = leg1_buckets(english[:n], ts.eng[:n], hyps["direct"][:n],
                                                         hyps["pivot"][:n], ts.ref[:n])
                if ts.meta and "direct" in entry["challenge"] and "pivot" in entry["challenge"]:
                    d_items = {it["id"]: it for it in entry["challenge"]["direct"]["items"]}
                    p_items = {it["id"]: it for it in entry["challenge"]["pivot"]["items"]}
                    entry["challenge_diff"] = [
                        {"id": k, "category": d_items[k]["category"], "direct_passed": d_items[k]["passed"],
                         "pivot_passed": p_items[k]["passed"], "direct": d_items[k]["hyp"], "pivot": p_items[k]["hyp"],
                         "direct_failures": d_items[k]["failures"], "pivot_failures": p_items[k]["failures"]}
                        for k in d_items if k in p_items and d_items[k]["checked"]
                        and d_items[k]["passed"] != p_items[k]["passed"]]
                out.setdefault(sysdir.name, {}).setdefault(tsdir.name, {})[ddir.name] = entry
                summary = "  ".join(
                    f"{r}: loop {v['loop_rate']:.1%} wrong-lang {v['wrong_language_rate']:.1%} "
                    f"numbers {v['number_preservation'] if v['number_preservation'] is None else format(v['number_preservation'], '.1%')}"
                    for r, v in entry["routes"].items())
                print(f"{sysdir.name:13s} {tsdir.name:10s} {ddir.name:19s} {summary}")
                for r, c in entry["challenge"].items():
                    print(f"{'':45s} challenge {r}: {c['passed']}/{c['checked']} checks passed")
    write_json(results_dir() / "analysis.json", out)
    print("wrote results/analysis.json")


if __name__ == "__main__":
    main()
