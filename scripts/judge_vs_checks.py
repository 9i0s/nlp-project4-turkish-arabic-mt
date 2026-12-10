"""How often the judge picks the translation that keeps the checked fact.

    python scripts/judge_vs_checks.py

Every challenge probe names one fact a reader needs (a name, a number, who did what to whom), and
scripts/analyze.py checks each translation for it with fixed rules. Where exactly one of the two
translations in a judged pair passes its check, the check gives an answer that does not come from any
LLM. This script counts how often the judge's verdict agrees with it, across every judged comparison
(routes, adapter, graph) and both directions.

It is a check on the judge that needs no person, not a replacement for the calibration the
announcement asks for (Cohen's kappa against independent bilingual decisions). The rule-based checks
can be wrong too: READ_NOTES records what we found when we read each item where the two disagree.
Writes results/judge/judge_vs_checks.json.
"""
import json

import _bootstrap  # noqa: F401

from mt4.config import load_config, results_dir
from mt4.io_utils import read_json, read_jsonl, write_json

# Our reading of every item where the judge's final verdict differs from the fact check.
READ_NOTES = {
    ("adapter", "tur_Latn-arb_Arab", "tr-ar-02"): (
        "A fair call: both say the municipality borrowed two paintings. The baseline uses the Arabic dual (لوحين, "
        "with a gender slip), which our number check does not count as 2; the judge said tie in round 1, changed "
        "its choice after the swap, so the item went to review."),
    ("adapter", "tur_Latn-arb_Arab", "tr-ar-34"): (
        "The judge is right and the check is wrong. The adapter keeps 1,250.50 but turns Turkish lira into US "
        "dollars (دولار أمريكي), which a number-only check cannot see. The baseline keeps the amount and the "
        "lira but writes 1،250.50 with an Arabic comma, which our number parser does not read (the same gap "
        "fails tr-ar-34 on both baseline routes equally)."),
}


def checks(analysis, system, dkey, route):
    entry = analysis.get(system, {}).get("challenge", {}).get(dkey, {}).get("challenge", {}).get(route)
    if not entry:
        return {}
    return {it["id"]: (it["passed"] if it["checked"] else None) for it in entry["items"]}


def main():
    cfg = load_config()
    judge = cfg["judge"]["model"]
    baseline = next(k for k, v in cfg["systems"].items() if v.get("role") == "baseline")
    analysis = read_json(results_dir() / "analysis.json")
    rows_dir = results_dir() / "judge" / judge / "rows"
    items, by_comp = [], {}
    for comp in cfg["judge"]["comparisons"]:
        (sa, ra), (sb, rb) = comp["a"], comp["b"]
        la, lb = comp["labels"]
        for d in cfg["directions"]:
            dkey = f"{d['src']}-{d['tgt']}"
            path = rows_dir / f"{comp['name']}__challenge__{dkey}.jsonl"
            if not path.exists():
                continue
            ca, cb = checks(analysis, sa, dkey, ra), checks(analysis, sb, dkey, rb)
            for r in read_jsonl(path):
                x, y = ca.get(r["item_id"]), cb.get(r["item_id"])
                if x is None or y is None or x == y:
                    continue                          # the check does not separate the two translations
                keeps = la if x else lb
                verdict = ("agrees" if r["final"] == keeps else
                           "review" if r["final"] == "review" else "tie" if r["final"] == "tie" else "disagrees")
                rec = {"comparison": comp["name"], "direction": dkey, "item_id": r["item_id"],
                       "category": r.get("category"), "check_prefers": keeps, "judge_final": r["final"],
                       "judge_round3": r["round3"], "verdict": verdict,
                       "note": READ_NOTES.get((comp["name"], dkey, r["item_id"]), "")}
                items.append(rec)
                c = by_comp.setdefault(comp["name"], {"items": 0, "agrees": 0, "review": 0, "tie": 0, "disagrees": 0})
                c["items"] += 1
                c[verdict] += 1
    total = {k: sum(c[k] for c in by_comp.values()) for k in ("items", "agrees", "review", "tie", "disagrees")}
    out = {"judge": judge, "baseline": baseline, "total": total, "by_comparison": by_comp, "items": items}
    write_json(results_dir() / "judge" / "judge_vs_checks.json", out)
    print(f"{total['items']} probes where one translation keeps the checked fact and the other does not: "
          f"judge agrees {total['agrees']}, review {total['review']}, tie {total['tie']}, disagrees {total['disagrees']}")
    for rec in items:
        if rec["verdict"] != "agrees":
            print(" ", rec["comparison"], rec["direction"], rec["item_id"], rec["verdict"], "|", rec["note"][:90])


if __name__ == "__main__":
    main()
