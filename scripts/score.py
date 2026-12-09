"""Score every translation output with BLEU and chrF++ (+ spBLEU when available), with 95% bootstrap
confidence intervals and paired direct-vs-pivot tests.

    python scripts/score.py            # writes results/metrics.json
"""
import argparse

import _bootstrap  # noqa: F401

from mt4 import metrics
from mt4.config import Direction, load_config, results_dir
from mt4.data import load_testset
from mt4.io_utils import read_lines, write_json

COMPARISONS = [("direct", "pivot"), ("oracle", "pivot"), ("direct", "oracle")]


def discover():
    base = results_dir() / "translations"
    for sysdir in sorted(p for p in base.glob("*") if p.is_dir()):
        for tsdir in sorted(p for p in sysdir.glob("*") if p.is_dir()):
            for ddir in sorted(p for p in tsdir.glob("*") if p.is_dir()):
                yield sysdir.name, tsdir.name, ddir.name, ddir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=None)
    args = ap.parse_args()
    cfg = load_config()
    n_samples = args.samples or cfg["metrics"]["bootstrap_samples"]
    conf = cfg["metrics"]["confidence"]
    names = ["bleu", "chrf"] + (["spbleu"] if metrics.available("spbleu") else [])
    print(f"metrics: {names}; bootstrap samples: {n_samples}")
    out = {}
    for system, testset, dkey, folder in discover():
        direction = Direction.parse(dkey)
        ts = load_testset(cfg, testset, direction)
        refs = [m["ref"] for m in ts.meta] if ts.meta else ts.ref
        hyps = {}
        for route in ["direct", "pivot", "oracle", "pivot_en"]:
            path = folder / f"{route}.txt"
            if path.exists():
                hyps[route] = read_lines(path)
        if not hyps:
            continue
        n = min(len(h) for h in hyps.values())
        partial = n < len(ts)
        groups = ts.docs[:n] if ts.docs else None
        entry = {"n": n, "partial": partial, "routes": {}, "comparisons": {}}
        for route, h in hyps.items():
            target_refs = ts.eng[:n] if route == "pivot_en" else refs[:n]
            if route == "pivot_en" and not any(target_refs):
                continue
            entry["routes"][route] = {
                m: metrics.score_with_ci(m, h[:n], target_refs, n_samples, conf, groups).as_dict() for m in names}
        for a, b in COMPARISONS:
            if a in hyps and b in hyps:
                entry["comparisons"][f"{a}-{b}"] = {
                    m: metrics.compare(m, hyps[a][:n], hyps[b][:n], refs[:n], n_samples, conf, groups) for m in names}
        out.setdefault(system, {}).setdefault(testset, {})[dkey] = entry
        line = "  ".join(f"{r}: BLEU {v['bleu']['value']:.1f} chrF++ {v['chrf']['value']:.1f}"
                         for r, v in entry["routes"].items())
        print(f"{system:13s} {testset:10s} {dkey:19s} n={n:5d}{' (partial)' if partial else ''}  {line}")
    write_json(results_dir() / "metrics.json", out)
    print("wrote results/metrics.json")


if __name__ == "__main__":
    main()
