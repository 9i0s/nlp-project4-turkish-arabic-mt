"""LLM-as-judge with the three rounds from the announcement, on every configured comparison.

    python scripts/judge.py                                   # Claude Haiku 5.5 on every comparison with outputs
    python scripts/judge.py --comparisons routes              # only direct vs pivot (the baseline comparison)
    python scripts/judge.py --judge local:qwen2.5-7b-instruct --tag council-qwen --compact --sample 60
    python scripts/judge.py --dry-run                         # offline mock judge, checks the plumbing

Order of work, as announced:
  1. build every pair (NTREX items from the frozen manifest's judge subset + every challenge item);
  2. write the A/B mapping down (results/judge/<tag>/mapping.jsonl) and record its SHA-256;
  3. judge every item in rounds 1-3; records hold only A / B / tie / review;
  4. only after all judgments are recorded: unblind (check the hash, map A/B back to the routes),
     apply the decision rule and flag every conflict for bilingual review.
Keys are read from the environment only (ANTHROPIC_API_KEY); in GitHub they are repository secrets.
"""
import argparse
import datetime as dt
import json
import os

import _bootstrap  # noqa: F401

from mt4.config import Direction, lang_name, load_config, results_dir
from mt4.data import load_testset, verify_frozen
from mt4.io_utils import read_json, read_jsonl, read_lines, write_json, write_jsonl
from mt4.judge import protocol
from mt4.judge.backends import make_backend

JUDGE_DIR = results_dir() / "judge"


def utc():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_pairs(cfg, manifest, comp, testset, direction, sample):
    (a_sys, a_route), (b_sys, b_route) = comp["a"], comp["b"]
    base = results_dir() / "translations"
    fa = base / a_sys / testset / direction.key / f"{a_route}.txt"
    fb = base / b_sys / testset / direction.key / f"{b_route}.txt"
    if not fa.exists() or not fb.exists():
        return []
    ts = load_testset(cfg, testset, direction)
    ca, cb = read_lines(fa), read_lines(fb)
    n = min(len(ca), len(cb), len(ts))
    if testset == "ntrex":
        ids = manifest["subsets"][direction.key]["judge_ids"]
        k = sample or int(cfg["judge"]["max_items"])
        keep = set(ids[:k])
    else:
        keep = set(ts.ids[:n])
    idx = [i for i in range(n) if ts.ids[i] in keep]
    refs = [ts.meta[i]["ref"][0] for i in idx] if ts.meta else [ts.ref[i] for i in idx]
    la, lb = comp["labels"]
    return protocol.make_pairs([ts.ids[i] for i in idx], [ts.src[i] for i in idx], refs, [ca[i] for i in idx],
                               [cb[i] for i in idx], la, lb, testset, direction.key, comp["name"],
                               [ts.meta[i] for i in idx] if ts.meta else None, seed=cfg["project"]["seed"])


def main():
    cfg = load_config()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--judge", default=cfg["judge"]["model"])
    ap.add_argument("--tag", default=None, help="output folder name under results/judge (default: the judge name)")
    ap.add_argument("--comparisons", default=None, help="comma list of comparison names (default: all with outputs)")
    ap.add_argument("--testsets", default="ntrex,challenge")
    ap.add_argument("--directions", default=None, help="comma list of direction keys (default: all)")
    ap.add_argument("--sample", type=int, default=0, help="first N frozen judge items per direction (0 = max_items)")
    ap.add_argument("--workers", type=int, default=cfg["judge"]["workers"])
    ap.add_argument("--compact", action="store_true", help="short verdict-only answers (small local judges)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--summary-only", action="store_true", help="jev: rebuild results/judge/jev.json from saved rows")
    args = ap.parse_args()
    if args.summary_only:
        if args.judge != "jev" or not (JUDGE_DIR / "jev" / "rows").exists():
            raise SystemExit("nothing to summarise")
        recs = {}
        for c in (JUDGE_DIR / "jev").glob("cache*.jsonl"):
            recs.update({r["key"]: r for r in read_jsonl(c)})
        jev_summary(cfg, JUDGE_DIR / "jev", recs)
        return

    manifest = verify_frozen(cfg)
    spec = "mock" if args.dry_run else args.judge
    if spec.startswith("claude") and not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set (use --dry-run to test the plumbing offline)")
    if spec == "jev":
        if not os.environ.get("TYPESAFE_API_KEY"):
            raise SystemExit("TYPESAFE_API_KEY is not set: Jev needs it (repository secret)")
        from mt4.judge.backends import JevBackend
        backend = JevBackend(threshold=float(cfg["judge"]["jev"]["threshold"]), model=cfg["judge"]["jev"]["model"])
    else:
        backend = make_backend(spec, cfg["judge"]["temperature"])
    tag = args.tag or backend.name
    out_dir = JUDGE_DIR / tag
    # one file set per job: a later run on other comparisons never overwrites an earlier sealed mapping
    parts = []
    if args.comparisons and args.comparisons != "routes":
        parts.append(args.comparisons.replace(",", "+"))
    if args.directions:
        parts.append(args.directions.replace(",", "+"))
    suffix = "".join(f"-{x}" for x in parts)
    wanted = set(args.comparisons.split(",")) if args.comparisons else None
    dirs = [Direction(d["src"], d["tgt"]) for d in cfg["directions"]]
    if args.directions:
        dirs = [d for d in dirs if d.key in set(args.directions.split(","))]

    groups = []
    for comp in cfg["judge"]["comparisons"]:
        if wanted and comp["name"] not in wanted:
            continue
        for testset in args.testsets.split(","):
            for d in dirs:
                pairs = build_pairs(cfg, manifest, comp, testset, d, args.sample)
                if pairs:
                    groups.append((comp, testset, d, pairs))
                    print(f"[{tag}] {comp['name']} {testset} {d.key}: {len(pairs)} items")
    if not groups:
        raise SystemExit("nothing to judge: no translations for the requested comparisons")
    all_pairs = [p for *_, ps in groups for p in ps]

    # 1-2. write the A/B mapping down before the first judgment
    record = {"judge": backend.name, "tag": tag, "rounds": "1 blind (A/B), 2 A/B swapped in a fresh request, 3 reference shown",
              "comparisons": sorted({c["name"] for c, *_ in groups}), "items": len(all_pairs),
              "compact": args.compact, "started_utc": utc()}
    mapping_path, cache_path = out_dir / f"mapping{suffix}.jsonl", out_dir / f"cache{suffix}.jsonl"
    record["mapping_file"] = str(mapping_path.relative_to(results_dir().parent))
    record["mapping_sha256"] = protocol.seal_mapping(all_pairs, mapping_path)
    record["sealed_utc"] = utc()
    runs_dir = JUDGE_DIR / "runs"
    write_json(runs_dir / f"{tag}{suffix}.json", record | {"status": "judging"})
    print(f"[{tag}] A/B mapping sealed: sha256 {record['mapping_sha256']}", flush=True)

    # 3. every judgment, recorded blind (A / B / tie / review only)
    records = {}
    for comp, testset, d, pairs in groups:
        print(f"[{tag}] judging {comp['name']} {testset} {d.key}", flush=True)
        records.update(protocol.run(pairs, backend, cfg["languages"][d.src]["variety"], cfg["languages"][d.tgt]["variety"],
                                    cache_path, args.workers, compact=args.compact,
                                    log=lambda m: print(m, flush=True)))
    record["judged_utc"] = utc()

    # 4. unblind only now
    mapping = protocol.read_mapping(mapping_path, record["mapping_sha256"])
    record["unblinded_utc"] = utc()
    summary_path = JUDGE_DIR / "summary.json"
    summary = read_json(summary_path) if summary_path.exists() else {}
    summary.setdefault(tag, {})
    mine = {}
    calls = tokens = errors = 0
    for comp, testset, d, pairs in groups:
        rows = protocol.unblind(pairs, records, mapping, backend.name)
        write_jsonl(out_dir / "rows" / f"{comp['name']}__{testset}__{d.key}.jsonl", rows)
        s = protocol.summarise(rows, *comp["labels"])
        summary[tag].setdefault(comp["name"], {}).setdefault(testset, {})[d.key] = s
        mine.setdefault(comp["name"], {}).setdefault(testset, {})[d.key] = s
        la, lb = comp["labels"]
        if s.get("n"):
            print(f"  {comp['name']} {testset} {lang_name(cfg, d.src)} → {lang_name(cfg, d.tgt)}: {la} {s[f'{la}_wins']}  "
                  f"{lb} {s[f'{lb}_wins']}  tie {s['ties']}  review {s['review']}  | same choice after swap "
                  f"{s['position_consistency']:.0%}  κ(r1,r2) {s['kappa_round1_vs_round2']:.2f}  "
                  f"sign test p={s['sign_test_p']:.3g}  flagged for bilingual review {s['bilingual_review_queue']}")
        tokens += s.get("tokens", 0)
        errors += s.get("judge_errors", 0)
    calls = sum(1 for r in records.values() if r.get("_usage"))
    write_json(summary_path, summary)
    write_json(out_dir / f"summary{suffix}.json", mine)
    record.update({"status": "done", "finished_utc": utc(), "calls": calls, "tokens": tokens, "items_with_judge_errors": errors})
    write_json(runs_dir / f"{tag}{suffix}.json", record)
    write_json(out_dir / f"run{suffix}.json", record)
    if backend.name == "jev":
        jev_summary(cfg, out_dir, records)
    print(json.dumps(record, indent=1))


def jev_coverage(out_dir, records, dkey, llm):
    """Jev's raw choices (before the confidence threshold) unblinded with the sealed mapping, and the cascade:
    at each threshold, the share of items Jev decides on its own (both rounds confident and consistent) and
    its agreement with the LLM judge on those items."""
    from collections import Counter

    mapping = {}
    for mp in out_dir.glob("mapping*.jsonl"):
        for line in mp.read_text(encoding="utf-8").splitlines():
            if line:
                rec = json.loads(line)
                if rec["testset"] == "ntrex" and rec["direction"] == dkey and rec["comparison"] == "routes":
                    mapping[rec["item_id"]] = rec
    by_item = {}
    for r in records.values():
        if r.get("testset") == "ntrex" and r.get("direction") == dkey and r.get("comparison") == "routes" \
                and r.get("round") in ("blind", "swap") and r["item_id"] in mapping:
            raw = r.get("jev_choice", r.get("verdict"))
            m = mapping[r["item_id"]][r["round"]]
            by_item.setdefault(r["item_id"], {})[r["round"]] = ({"A": m["A"], "B": m["B"]}.get(raw, raw),
                                                               r.get("confidence", 1.0))
    raw_final = {}
    for i, rr in by_item.items():
        if "blind" in rr and "swap" in rr:
            raw_final[i] = rr["blind"][0] if rr["blind"][0] == rr["swap"][0] else "review"
    curve = []
    for t in (0.5, 0.6, 0.7, 0.8, 0.9):
        accepted = [i for i, rr in by_item.items() if "blind" in rr and "swap" in rr and rr["blind"][0] == rr["swap"][0]
                    and min(rr["blind"][1], rr["swap"][1]) >= t and rr["blind"][0] != "review"]
        agree = [i for i in accepted if i in llm]
        curve.append({"threshold": t, "decided_share": len(accepted) / len(by_item) if by_item else None,
                      "agreement_with_llm": (sum(raw_final[i] == llm[i]["final"] for i in agree) / len(agree)) if agree else None,
                      "n_decided": len(accepted)})
    return {"raw_final_counts": dict(Counter(raw_final.values())), "cascade": curve}


def jev_summary(cfg, out_dir, records):
    """Jev next to the LLM judge: agreement (Cohen's kappa) on the same items, confidence, final counts."""
    from collections import Counter

    from mt4.judge.agreement import cohen_kappa

    main = cfg["judge"]["model"]
    out = {"threshold": cfg["judge"]["jev"]["threshold"], "llm_judge": main, "directions": {}, "finals": {}}
    confs = [r.get("confidence") for r in records.values() if r.get("confidence") is not None]
    models = Counter(r.get("model") for r in records.values() if r.get("model"))
    for path in sorted((out_dir / "rows").glob("routes__ntrex__*.jsonl")):
        dkey = path.stem.split("__")[-1]
        rows = {r["item_id"]: r for r in read_jsonl(path)}
        llm_path = JUDGE_DIR / main / "rows" / path.name
        llm = {r["item_id"]: r for r in read_jsonl(llm_path)} if llm_path.exists() else {}
        both = [i for i in rows if i in llm]
        dconf = [r.get("confidence") for r in records.values()
                 if r.get("direction") == dkey and r.get("testset") == "ntrex" and r.get("confidence") is not None]
        out["directions"][dkey] = {
            "n": len(rows), "final_counts": dict(Counter(r["final"] for r in rows.values())),
            "kappa_vs_llm": cohen_kappa([rows[i]["final"] for i in both], [llm[i]["final"] for i in both]) if both else None,
            "agreement_vs_llm": (sum(rows[i]["final"] == llm[i]["final"] for i in both) / len(both)) if both else None,
            "mean_confidence": (sum(dconf) / len(dconf)) if dconf else None,
            "low_confidence_share": (sum(c < out["threshold"] for c in dconf) / len(dconf)) if dconf else None,
            "model": models.most_common(1)[0][0] if models else None,
        }
        out["finals"][dkey] = {i: r["final"] for i, r in rows.items()}
        out["directions"][dkey].update(jev_coverage(out_dir, records, dkey, llm))
    out["mean_confidence_all"] = (sum(confs) / len(confs)) if confs else None
    write_json(JUDGE_DIR / "jev.json", out)
    print("wrote results/judge/jev.json")


if __name__ == "__main__":
    main()
