"""Rebuild results/judge/summary.json and results/judge/runs/ from each judge's own files.

    python scripts/rebuild_summaries.py

Every judge run writes its own results/judge/<tag>/summary<suffix>.json and run<suffix>.json, and also
merges them into the shared results/judge/summary.json. Workflows that run at the same time can overwrite
each other's copy of the shared file, so before the final report we rebuild it from the per-judge files,
which no other run touches.
"""
import _bootstrap  # noqa: F401

from mt4.config import load_config, results_dir
from mt4.io_utils import read_json, write_json

JUDGE_DIR = results_dir() / "judge"


def main():
    cfg = load_config()
    main_tag = cfg["judge"]["model"]
    tags = sorted((d.name for d in JUDGE_DIR.iterdir() if d.is_dir() and d.name not in ("runs",)),
                  key=lambda t: (t != main_tag, t != "jev", t))
    summary, n_runs = {}, 0
    for tag in tags:
        for part in sorted((JUDGE_DIR / tag).glob("summary*.json")):
            for comp, by_ts in read_json(part).items():
                for testset, by_d in by_ts.items():
                    summary.setdefault(tag, {}).setdefault(comp, {}).setdefault(testset, {}).update(by_d)
        for part in sorted((JUDGE_DIR / tag).glob("run*.json")):
            write_json(JUDGE_DIR / "runs" / f"{tag}{part.stem[3:]}.json", read_json(part))
            n_runs += 1
    write_json(JUDGE_DIR / "summary.json", summary)
    print(f"rebuilt results/judge/summary.json ({', '.join(summary)}) and {n_runs} run records")


if __name__ == "__main__":
    main()
