"""Turn review-desk labels into review/labels_<direction>.csv for scripts/review_agreement.py.

    python scripts/desk_labels_to_csv.py desk_labels.jsonl [--pass 2]

The input holds the desk's "labels" documents, one JSON object per line, either bare
({"direction": ..., "item_id": ..., "label": ..., "pass": 2, "ms": ...}) or wrapped as the database
returns them ({"id": ..., "data": {...}}). Only labels of the chosen pass are kept (the careful pass is 3;
pass-1 labels have no "pass" field, pass 2 was also set aside). Rows follow the frozen calibration order, and the script says whether
the labelled items are the first N of that order with none skipped.
"""
import argparse
import csv
import json

import _bootstrap  # noqa: F401

from mt4.config import ROOT, load_config


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dump")
    ap.add_argument("--pass", dest="pass_no", type=int, default=3)
    args = ap.parse_args()
    cfg = load_config()
    recs = []
    with open(args.dump, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                obj = json.loads(line)
                recs.append(obj.get("data", obj))
    for d in cfg["directions"]:
        dkey = f"{d['src']}-{d['tgt']}"
        sheet = ROOT / "review" / f"calibration_{dkey}.csv"
        with open(sheet, encoding="utf-8-sig") as f:
            order = [r["item_id"] for r in csv.DictReader(f)]
        mine = {r["item_id"]: r for r in recs
                if r.get("direction") == dkey and r.get("pass") == args.pass_no and r.get("label")}
        reviewers = {r.get("reviewer") for r in mine.values()}
        if len(reviewers) > 1:
            raise SystemExit(f"{dkey}: labels from {len(reviewers)} reviewers; export one reviewer at a time")
        out = ROOT / "review" / f"labels_{dkey}.csv"
        with open(out, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["item_id", "label", "notes", "seconds"])
            for item in order:
                r = mine.get(item)
                if r:
                    ms = r.get("ms") or 0
                    w.writerow([item, r["label"], r.get("notes", ""), f"{ms / 1000:.1f}" if ms else ""])
        n = len(mine)
        prefix = all(i in mine for i in order[:n])
        print(f"{dkey}: {n} labels (pass {args.pass_no}) -> {out.relative_to(ROOT)}; "
              + ("the first %d items in the frozen order, none skipped" % n if prefix else
                 "items skipped: " + ", ".join(i for i in order[:n] if i not in mine)))


if __name__ == "__main__":
    main()
