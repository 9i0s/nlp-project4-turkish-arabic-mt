"""COMET (Unbabel/wmt22-comet-da): a neural metric trained on human quality judgments.

It reads source, hypothesis and reference with XLM-R, so unlike BLEU it can credit a correct
paraphrase and punish a fluent output with the wrong meaning. Used as a second, non-LLM check
next to the judge.

    pip install unbabel-comet          # needs PyTorch
    python scripts/comet_score.py --system nllb600m --direction tur_Latn-arb_Arab
    python scripts/comet_score.py --summarise        # results/comet/summary.json (CIs + paired tests)
"""
import argparse
import time

import numpy as np

import _bootstrap  # noqa: F401

from mt4.config import Direction, load_config, results_dir
from mt4.data import load_testset
from mt4.io_utils import read_json, read_lines, write_json
from mt4.stats import bootstrap_mean

ROUTES = ["direct", "pivot"]
COMET_DIR = results_dir() / "comet"


def score(cfg, system, direction, testset, batch_size):
    from mt4.metrics import comet_scores

    folder = results_dir() / "translations" / system / testset / direction.key
    ts = load_testset(cfg, testset, direction)
    for route in ROUTES:
        path = folder / f"{route}.txt"
        out = COMET_DIR / system / testset / direction.key / f"{route}.json"
        if not path.exists() or out.exists():
            continue
        hyps = read_lines(path)
        n = min(len(hyps), len(ts))
        srcs = ts.eng[:n] if route == "oracle" else ts.src[:n]
        t0 = time.time()
        seg = comet_scores(srcs, hyps[:n], ts.ref[:n], batch_size=batch_size)
        write_json(out, {"system": system, "testset": testset, "direction": direction.key, "route": route,
                         "model": "Unbabel/wmt22-comet-da", "n": n, "mean": float(np.mean(seg)), "segments": seg})
        print(f"{system} {testset} {direction.key} {route}: COMET {np.mean(seg):.4f} ({n} segs, {time.time() - t0:.0f}s)")


def summarise(cfg):
    out = {}
    for f in sorted(COMET_DIR.glob("*/*/*/*.json")):
        d = read_json(f)
        out.setdefault(d["system"], {}).setdefault(d["testset"], {}).setdefault(d["direction"], {})[d["route"]] = d
    summary = {}
    rng = np.random.default_rng(cfg["project"]["seed"])
    for system, by_ts in out.items():
        for testset, by_d in by_ts.items():
            for dkey, routes in by_d.items():
                entry = {r: bootstrap_mean(v["segments"]).as_dict() for r, v in routes.items()}
                if "direct" in routes and "pivot" in routes:
                    a, b = np.asarray(routes["direct"]["segments"]), np.asarray(routes["pivot"]["segments"])
                    diffs = a - b
                    reps = np.array([diffs[rng.integers(0, len(diffs), len(diffs))].mean() for _ in range(2000)])
                    entry["direct-pivot"] = {"delta": float(diffs.mean()), "lo": float(np.quantile(reps, 0.025)),
                                             "hi": float(np.quantile(reps, 0.975)),
                                             "p_value": float(min(1.0, 2 * min((reps <= 0).mean(), (reps >= 0).mean()))),
                                             "direct_better_share": float((diffs > 0).mean())}
                summary.setdefault(system, {}).setdefault(testset, {})[dkey] = entry
    # bonus systems (the adapter) against the baseline's routes, paired on the same segments
    baseline = next((k for k, v in cfg["systems"].items() if v.get("role") == "baseline"), None)
    for system, by_ts in out.items():
        if system == baseline or baseline not in out:
            continue
        for testset, by_d in by_ts.items():
            for dkey, routes in by_d.items():
                base = out[baseline].get(testset, {}).get(dkey, {})
                if "direct" not in routes:
                    continue
                for broute, bv in base.items():
                    a = np.asarray(routes["direct"]["segments"])
                    b = np.asarray(bv["segments"])
                    if len(a) != len(b):
                        continue
                    diffs = a - b
                    reps = np.array([diffs[rng.integers(0, len(diffs), len(diffs))].mean() for _ in range(2000)])
                    summary.setdefault("_vs_baseline", {}).setdefault(system, {}).setdefault(testset, {}) \
                        .setdefault(dkey, {})[f"baseline_{broute}"] = {
                            "delta": float(diffs.mean()), "lo": float(np.quantile(reps, 0.025)),
                            "hi": float(np.quantile(reps, 0.975)),
                            "p_value": float(min(1.0, 2 * min((reps <= 0).mean(), (reps >= 0).mean()))),
                            "better_share": float((diffs > 0).mean())}
    write_json(COMET_DIR / "summary.json", summary)
    print("wrote results/comet/summary.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system")
    ap.add_argument("--direction")
    ap.add_argument("--testsets", default="ntrex,challenge")
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--summarise", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    if args.summarise:
        summarise(cfg)
        return
    for testset in args.testsets.split(","):
        score(cfg, args.system, Direction.parse(args.direction), testset, args.batch_size)


if __name__ == "__main__":
    main()
