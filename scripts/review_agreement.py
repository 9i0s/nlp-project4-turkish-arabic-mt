"""Calibrate the judge: Cohen's kappa between the bilingual reviewer and the LLM judge, per direction.

    python scripts/review_agreement.py [--judge claude-haiku-5-5]
Reads review/calibration_<direction>.csv (filled) + results/judge/rows/<judge>/..., writes
results/judge/calibration.json and lists every disagreement for inspection.
"""
import argparse
import csv

import _bootstrap  # noqa: F401

from mt4.config import ROOT, load_config, results_dir
from mt4.io_utils import read_json, read_jsonl, write_json
from mt4.judge.agreement import cohen_kappa_ci, confusion, interpret, percent_agreement

LABELS = ["direct", "pivot", "tie", "review"]


def main():
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", default=cfg["judge"]["model"])
    args = ap.parse_args()
    key = read_json(ROOT / "review" / "calibration_key.json")
    system = key["system"]
    out = {"judge": args.judge, "system": system, "directions": {}}
    for d in cfg["directions"]:
        dkey = f"{d['src']}-{d['tgt']}"
        sheet = ROOT / "review" / f"calibration_{dkey}.csv"
        rows_path = results_dir() / "judge" / "rows" / args.judge / f"{system}__ntrex__{dkey}.jsonl"
        if not sheet.exists() or not rows_path.exists():
            print(f"{dkey}: missing sheet or judge rows")
            continue
        judge = {r["item_id"]: r for r in read_jsonl(rows_path)}
        human, machine, blind, disagreements = [], [], [], []
        labels_csv = ROOT / "review" / f"labels_{dkey}.csv"        # exported from review/review.html
        source = labels_csv if labels_csv.exists() else sheet
        with open(source, encoding="utf-8-sig") as f:
            for rec in csv.DictReader(f):
                label = (rec.get("label (A/B/tie/review)") or rec.get("label") or "").strip()
                if not label:
                    continue
                ab = key["items"][f"{dkey}|{rec['item_id']}"]
                h = {"a": ab["A"], "b": ab["B"], "tie": "tie", "review": "review"}.get(label.lower())
                j = judge.get(rec["item_id"])
                if h is None or j is None:
                    continue
                human.append(h)
                machine.append(j["final"])
                blind.append(j["blind"])
                if h != j["final"]:
                    disagreements.append({"item_id": rec["item_id"], "human": h, "judge": j["final"],
                                          "judge_rationale": j["rationale_blind"], "notes": rec.get("notes", "")})
        if not human:
            print(f"{dkey}: no labels yet")
            continue
        k, lo, hi = cohen_kappa_ci(human, machine)
        kb = cohen_kappa_ci(human, blind)
        out["directions"][dkey] = {
            "n": len(human), "percent_agreement": percent_agreement(human, machine),
            "kappa": {"value": k, "lo": lo, "hi": hi, "reading": interpret(k)},
            "kappa_blind_pass_only": {"value": kb[0], "lo": kb[1], "hi": kb[2]},
            "labels": LABELS, "confusion_human_rows_judge_cols": confusion(human, machine, LABELS),
            "disagreements": disagreements,
        }
        print(f"{dkey}: n={len(human)} agreement {percent_agreement(human, machine):.0%} "
              f"kappa {k:.2f} [{lo:.2f}, {hi:.2f}] ({interpret(k)}); {len(disagreements)} disagreements to inspect")
    write_json(results_dir() / "judge" / "calibration.json", out)


if __name__ == "__main__":
    main()
