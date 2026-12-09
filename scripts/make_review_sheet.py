"""Create the blind calibration sheets for the bilingual reviewer (one per direction).

    python scripts/make_review_sheet.py
    -> review/calibration_tur_Latn-arb_Arab.csv  (open in Excel / Google Sheets, fill the `label` column)
    -> review/calibration_key.json                (which route is A or B; do not open before labelling)

Label each row A, B, tie or review exactly as the judge does: read the source first, mark who does what
to whom and the details, then decide. Use `review` when the source itself is ambiguous.
"""
import csv
import random

import _bootstrap  # noqa: F401

from mt4.config import ROOT, Direction, load_config, results_dir
from mt4.data import load_testset, verify_frozen
from mt4.io_utils import read_lines, write_json

REVIEW_DIR = ROOT / "review"


def main():
    cfg = load_config()
    manifest = verify_frozen(cfg)
    system = next(k for k, v in cfg["systems"].items() if v.get("role") == "baseline")   # NLLB-200 baseline
    key = {"system": system, "items": {}}
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for d in cfg["directions"]:
        direction = Direction(d["src"], d["tgt"])
        folder = results_dir() / "translations" / system / "ntrex" / direction.key
        if not (folder / "pivot.txt").exists():
            print(f"no outputs yet for {system} {direction.key}")
            continue
        ts = load_testset(cfg, "ntrex", direction)
        direct, pivot = read_lines(folder / "direct.txt"), read_lines(folder / "pivot.txt")
        pos = {i: k for k, i in enumerate(ts.ids)}
        path = REVIEW_DIR / f"calibration_{direction.key}.csv"
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["row", "item_id", f"source ({cfg['languages'][direction.src]['name']})", "candidate_A",
                        "candidate_B", "label (A/B/tie/review)", "notes"])
            for row, item_id in enumerate(manifest["subsets"][direction.key]["calibration_ids"], 1):
                k = pos[item_id]
                flip = random.Random(f"review:{item_id}").random() < 0.5
                a, b = ("pivot", "direct") if flip else ("direct", "pivot")
                cands = {"direct": direct[k], "pivot": pivot[k]}
                w.writerow([row, item_id, ts.src[k], cands[a], cands[b], "", ""])
                key["items"][f"{direction.key}|{item_id}"] = {"A": a, "B": b}
        print(f"wrote {path.relative_to(ROOT)}")
    write_json(REVIEW_DIR / "calibration_key.json", key)


if __name__ == "__main__":
    main()
