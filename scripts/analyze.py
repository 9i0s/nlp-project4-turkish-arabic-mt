"""Automatic error analysis of every output + challenge-set fact checks.

    python scripts/analyze.py          # writes results/analysis.json
"""
from collections import defaultdict

import _bootstrap  # noqa: F401

from mt4.analysis import FLAG_NAMES, check_item, segment_flags, summarise_flags
from mt4.config import Direction, load_config, results_dir
from mt4.data import load_testset
from mt4.io_utils import read_lines, write_json

ROUTES = ["direct", "pivot", "oracle"]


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
                    srcs = ts.eng if route == "oracle" else ts.src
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
