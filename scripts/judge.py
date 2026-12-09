"""LLM-as-judge: direct vs pivot, three passes per item (blind, swapped, reference revealed).

    export ANTHROPIC_API_KEY=...                       # never commit keys; in GitHub use a repo secret
    python scripts/judge.py                            # main judge from config.yaml on every system
    python scripts/judge.py --max-items 300            # judge a seeded sample of NTREX (+ all challenge items)
    python scripts/judge.py --council                  # bonus: every council model on a sample, Fleiss' kappa
    python scripts/judge.py --jev                      # bonus: JEV cascade (needs TYPESAFE_API_KEY)
    python scripts/judge.py --dry-run                  # offline mock judge, checks the plumbing
"""
import argparse
import os
from collections import Counter
from itertools import combinations

import _bootstrap  # noqa: F401

from mt4.config import Direction, lang_name, load_config, results_dir
from mt4.data import load_testset
from mt4.io_utils import read_json, read_lines, write_json, write_jsonl
from mt4.judge import protocol
from mt4.judge.agreement import cohen_kappa, fleiss_kappa
from mt4.judge.backends import JEVJudge, make_backend
from mt4.judge.sampling import judge_ids

JUDGE_DIR = results_dir() / "judge"


def build_pairs(cfg, system, testset, direction, max_items):
    folder = results_dir() / "translations" / system / testset / direction.key
    if not (folder / "direct.txt").exists() or not (folder / "pivot.txt").exists():
        return []
    ts = load_testset(cfg, testset, direction)
    direct, pivot = read_lines(folder / "direct.txt"), read_lines(folder / "pivot.txt")
    n = min(len(direct), len(pivot), len(ts))
    keep = set(judge_ids(cfg, ts.ids[:n], direction, max_items)) if testset == "ntrex" else set(ts.ids[:n])
    idx = [i for i in range(n) if ts.ids[i] in keep]
    refs = [ts.meta[i]["ref"][0] for i in idx] if ts.meta else [ts.ref[i] for i in idx]
    return protocol.make_pairs([ts.ids[i] for i in idx], [ts.src[i] for i in idx], refs,
                               [direct[i] for i in idx], [pivot[i] for i in idx], "direct", "pivot",
                               testset, direction.key, system, [ts.meta[i] for i in idx] if ts.meta else None,
                               seed=cfg["project"]["seed"])


def systems_with_outputs():
    base = results_dir() / "translations"
    return sorted(p.name for p in base.glob("*") if p.is_dir() and not p.name.startswith("_"))


def run_judge(cfg, judge_name, systems, testsets, max_items, workers, dry_run=False, tag=None):
    backend = make_backend("mock" if dry_run else judge_name, cfg["judge"]["temperature"])
    tag = tag or backend.name
    cache = JUDGE_DIR / "cache" / f"{tag}.jsonl"
    summary = {}
    all_rows = {}
    for system in systems:
        for testset in testsets:
            for d in cfg["directions"]:
                direction = Direction(d["src"], d["tgt"])
                pairs = build_pairs(cfg, system, testset, direction, max_items)
                if not pairs:
                    continue
                print(f"[{tag}] {system} {testset} {direction.key}: {len(pairs)} items")
                records = protocol.run(pairs, backend, cfg["languages"][direction.src]["variety"],
                                       cfg["languages"][direction.tgt]["variety"], cache, workers)
                rows = protocol.aggregate(pairs, records, backend.name)
                write_jsonl(JUDGE_DIR / "rows" / tag / f"{system}__{testset}__{direction.key}.jsonl", rows)
                s = protocol.summarise(rows)
                summary.setdefault(system, {}).setdefault(testset, {})[direction.key] = s
                all_rows[(system, testset, direction.key)] = rows
                print(f"    direct {s['direct_wins']}  pivot {s['pivot_wins']}  tie {s['ties']}  review {s['review']}"
                      f"  | swap-consistent {s['position_consistency']:.0%}  kappa(blind,swap) {s['kappa_blind_vs_swap']:.2f}"
                      f"  sign-test p={s['sign_test_p']:.3g}")
    return tag, summary, all_rows


def main():
    cfg = load_config()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--judge", default=cfg["judge"]["model"])
    ap.add_argument("--systems", default=None)
    ap.add_argument("--testsets", default="ntrex,challenge")
    ap.add_argument("--max-items", type=int, default=cfg["judge"]["max_items"])
    ap.add_argument("--workers", type=int, default=cfg["judge"]["workers"])
    ap.add_argument("--council", action="store_true")
    ap.add_argument("--jev", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    systems = args.systems.split(",") if args.systems else systems_with_outputs()
    testsets = args.testsets.split(",")
    if not args.dry_run and not os.environ.get("ANTHROPIC_API_KEY") and not args.judge.count(":"):
        raise SystemExit("ANTHROPIC_API_KEY is not set (use --dry-run to test the plumbing offline)")

    summary_path = JUDGE_DIR / "summary.json"
    all_summaries = read_json(summary_path) if summary_path.exists() else {}
    tag, summary, rows = run_judge(cfg, args.judge, systems, testsets, args.max_items, args.workers, args.dry_run)
    all_summaries[tag] = summary
    write_json(summary_path, all_summaries)

    if args.council:
        council(cfg, systems, args.workers, args.dry_run)
    if args.jev:
        jev(cfg, systems, rows, tag)


def council(cfg, systems, workers, dry_run):
    """Every council model judges the same sample; majority vote + Fleiss' and pairwise Cohen's kappa."""
    members = cfg["judge"]["council"]
    sample = int(cfg["judge"]["council_sample"])
    primary = systems[0]
    votes = {}
    for m in members:
        tag = f"{m}-council" if not dry_run else f"mock-{m}"
        _, _, rows = run_judge(cfg, m, [primary], ["ntrex"], sample, workers, dry_run, tag=tag)
        for (system, testset, dkey), rs in rows.items():
            for r in rs:
                votes.setdefault((dkey, r["item_id"]), {})[m] = r["final"]
    out = {"members": members, "system": primary, "directions": {}}
    for d in cfg["directions"]:
        dkey = f"{d['src']}-{d['tgt']}"
        items = [(k[1], v) for k, v in votes.items() if k[0] == dkey and len(v) == len(members)]
        if not items:
            continue
        ratings = [[v[m] for m in members] for _, v in items]
        majority = [Counter(r).most_common(1)[0][0] for r in ratings]
        out["directions"][dkey] = {
            "n": len(items),
            "fleiss_kappa": fleiss_kappa(ratings),
            "pairwise_cohen": {f"{a} vs {b}": cohen_kappa([v[a] for _, v in items], [v[b] for _, v in items])
                               for a, b in combinations(members, 2)},
            "majority": dict(Counter(majority)),
            "unanimous_share": sum(len(set(r)) == 1 for r in ratings) / len(ratings),
        }
        print(f"[council] {dkey}: Fleiss kappa {out['directions'][dkey]['fleiss_kappa']:.2f}  majority {dict(Counter(majority))}")
    write_json(JUDGE_DIR / "council.json", out)


def jev(cfg, systems, llm_rows, llm_tag):
    if not os.environ.get("TYPESAFE_API_KEY"):
        print("[jev] TYPESAFE_API_KEY not set; skipping the JEV cascade")
        return
    backend = JEVJudge()
    out = {}
    for (system, testset, dkey), rows in llm_rows.items():
        direction = Direction.parse(dkey)
        pairs = build_pairs(cfg, system, testset, direction, cfg["judge"]["max_items"])
        by_id = {r["item_id"]: r for r in rows}
        res = protocol.jev_cascade(pairs, backend, lang_name(cfg, direction.src), lang_name(cfg, direction.tgt),
                                   cfg["judge"]["jev_threshold"], JUDGE_DIR / "cache" / "jev.jsonl")
        acc = [r for r in res if r["accepted"]]
        both = [r for r in res if r["llm_final"] is not None]
        out.setdefault(system, {}).setdefault(testset, {})[dkey] = {
            "n": len(res), "accepted_share": len(acc) / len(res) if res else None,
            "escalated": len(res) - len(acc),
            "kappa_jev_vs_llm": cohen_kappa([r["jev"] for r in both], [r["llm_final"] for r in both]),
            "cascade_counts": dict(Counter(r["cascade"] for r in res)),
            "rows": res,
        }
        print(f"[jev] {system} {testset} {dkey}: accepted {len(acc)}/{len(res)}  cascade {dict(Counter(r['cascade'] for r in res))}")
        _ = by_id
    write_json(JUDGE_DIR / "jev.json", out)


if __name__ == "__main__":
    main()
