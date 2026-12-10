"""Bonus "A council of judges": several judges from different vendors, most common choice wins.

    python scripts/council.py

Announcement: "Use several judges from different vendors and take the most common choice. Report kappa
between the judges. Pick judges that do not agree with each other too much: if two judges always agree,
you do not need the second one."

Members and their vendors come from config.yaml (judge.council). Each member ran the same three rounds on
the same items (scripts/judge.py; the open-weights members through a local llama.cpp server in the
council workflow). This script reads each member's final verdicts, takes the most common choice per item
(a tie between choices goes to "review"), and reports Fleiss' kappa, pairwise Cohen's kappa, and which
pairs are redundant (kappa at or above judge.council.redundant_kappa).
"""
from collections import Counter
from itertools import combinations

import _bootstrap  # noqa: F401

from mt4.config import load_config, results_dir
from mt4.data import verify_frozen
from mt4.io_utils import read_json, read_jsonl, write_json
from mt4.judge.agreement import cohen_kappa, fleiss_kappa

JUDGE_DIR = results_dir() / "judge"


def tag_of(member, cfg):
    if member.get("from_main_judge"):
        return cfg["judge"]["model"]
    return "council-" + member["spec"].split(":", 1)[-1]


def majority(votes):
    counts = Counter(votes).most_common()
    if len(counts) > 1 and counts[0][1] == counts[1][1]:
        return "review"                      # no single most common choice: a human decides
    return counts[0][0]


def merge_member_files(cfg):
    """Each council job wrote its own summary-<direction>.json and run-<direction>.json; fold them into
    results/judge/summary.json and results/judge/runs/."""
    summary_path = JUDGE_DIR / "summary.json"
    summary = read_json(summary_path) if summary_path.exists() else {}
    for m in cfg["judge"]["council"]["members"]:
        tag = tag_of(m, cfg)
        if m.get("from_main_judge") or not (JUDGE_DIR / tag).exists():
            continue
        for part in sorted((JUDGE_DIR / tag).glob("summary*.json")):
            for comp, by_ts in read_json(part).items():
                for testset, by_d in by_ts.items():
                    summary.setdefault(tag, {}).setdefault(comp, {}).setdefault(testset, {}).update(by_d)
        for part in sorted((JUDGE_DIR / tag).glob("run*.json")):
            write_json(JUDGE_DIR / "runs" / f"{tag}{part.stem[3:]}.json", read_json(part))
    write_json(summary_path, summary)



def swap_diagnostics(tag, dkey, items):
    """How a member behaves under the swap round: same choice after A/B swap, and how often it simply picks
    the translation shown first (A) when it picks one. A judge that always picks A fails round 2 on every
    item, so its verdicts all go to review."""
    rows = {r["item_id"]: r for r in read_jsonl(JUDGE_DIR / tag / "rows" / f"routes__ntrex__{dkey}.jsonl")}
    first = Counter()
    for cache in sorted((JUDGE_DIR / tag).glob("cache*.jsonl")):
        for r in read_jsonl(cache):
            parts = r["key"].split("|")
            if len(parts) < 6 or parts[2] != "routes" or parts[3] != "ntrex" or parts[4] != dkey or parts[5] not in items:
                continue
            if parts[1] in ("blind", "swap") and r.get("verdict") in ("A", "B"):
                first[r["verdict"]] += 1
    picked = first["A"] + first["B"]
    sel = [rows[i] for i in items if i in rows]
    return {"same_choice_after_swap": sum(r["consistent"] for r in sel) / len(sel) if sel else None,
            "picks_first_shown": first["A"] / picked if picked else None, "ab_answers": picked,
            "decided": sum(r["final"] != "review" for r in sel), "unusable_replies": sum(bool(r["judge_errors"]) for r in sel)}

def main():
    cfg = load_config()
    manifest = verify_frozen(cfg)
    merge_member_files(cfg)
    cc = cfg["judge"]["council"]
    members = cc["members"]
    sample = int(cc["sample"])
    threshold = float(cc["redundant_kappa"])
    out = {"members": [{"spec": m["spec"], "vendor": m["vendor"], "tag": tag_of(m, cfg)} for m in members],
           "rule": "most common final choice; a tie between choices -> review", "redundant_kappa": threshold,
           "directions": {}, "finals": {}}
    for d in cfg["directions"]:
        dkey = f"{d['src']}-{d['tgt']}"
        wanted = manifest["subsets"][dkey]["judge_ids"][:sample]
        finals = {}
        for m in members:
            path = JUDGE_DIR / tag_of(m, cfg) / "rows" / f"routes__ntrex__{dkey}.jsonl"
            if path.exists():
                finals[m["spec"]] = {r["item_id"]: r["final"] for r in read_jsonl(path)}
        present = [m["spec"] for m in members if m["spec"] in finals]
        main = next((m["spec"] for m in members if m.get("from_main_judge")), None)
        if len(present) < 2:
            print(f"{dkey}: only {len(present)} council member(s) have results")
            continue
        items = [i for i in wanted if all(i in finals[m] for m in present)]
        ratings = [[finals[m][i] for m in present] for i in items]
        maj = {i: majority(r) for i, r in zip(items, ratings)}
        pairwise = {f"{a} vs {b}": cohen_kappa([finals[a][i] for i in items], [finals[b][i] for i in items])
                    for a, b in combinations(present, 2)}
        redundant = [pair for pair, k in pairwise.items() if k >= threshold]
        vs_majority = {m: cohen_kappa([finals[m][i] for i in items], [maj[i] for i in items]) for m in present}
        out["directions"][dkey] = {
            "n": len(items), "members": present,
            "fleiss_kappa": fleiss_kappa(ratings),
            "pairwise_cohen": pairwise,
            "redundant": redundant,
            "kappa_member_vs_majority": vs_majority,
            "majority": dict(Counter(maj.values())),
            "unanimous_share": sum(len(set(r)) == 1 for r in ratings) / len(ratings) if ratings else None,
            "member_counts": {m: dict(Counter(finals[m][i] for i in items)) for m in present},
            "swap_test": {m: swap_diagnostics(tag_of(next(x for x in members if x["spec"] == m), cfg), dkey, set(items))
                          for m in present},
            "kappa_vs_main_judge": {m: cohen_kappa([finals[m][i] for i in items], [finals[main][i] for i in items])
                                    for m in present if m != main} if main in present else {},
        }
        out["finals"][dkey] = maj
        print(f"{dkey}: n={len(items)} Fleiss κ {out['directions'][dkey]['fleiss_kappa']:.2f}  majority {dict(Counter(maj.values()))}")
        for pair, k in pairwise.items():
            print(f"   {pair}: κ {k:.2f}{'  (redundant)' if k >= threshold else ''}")
    write_json(JUDGE_DIR / "council.json", out)
    print("wrote results/judge/council.json")


if __name__ == "__main__":
    main()
