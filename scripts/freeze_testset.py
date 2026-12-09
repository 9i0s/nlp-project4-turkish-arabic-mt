"""Freeze the held-out items before any output is produced (announcement: "Test set").

    python scripts/freeze_testset.py            # writes data/frozen/MANIFEST.json (refuses to overwrite)
    python scripts/freeze_testset.py --check    # verify the current items against the manifest

The manifest stores, per test set and direction, the number of items, the first and last item id and
a SHA-256 over every item (id, source, references and checks). It also fixes the two subsets drawn from
the held-out items with the project seed: the calibration subset the bilingual reviewer labels, and the
items the LLM judge sees. Every translation run checks the manifest and records its hash.
"""
import argparse
import datetime as dt
import hashlib
import json
import subprocess

import _bootstrap  # noqa: F401

from mt4.config import Direction, load_config
from mt4.data import RAW_DIR, build_testsets, frozen_entries, load_testset, manifest_path, verify_frozen
from mt4.judge.sampling import calibration_ids, judge_ids


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--judge-items", type=int, default=300, help="NTREX items per direction for the LLM judge")
    ap.add_argument("--reason", default="", help="required when re-freezing an existing manifest")
    args = ap.parse_args()
    cfg = load_config()
    build_testsets(cfg)
    path = manifest_path(cfg)
    if args.check:
        verify_frozen(cfg)
        print(f"OK: held-out items match {path.relative_to(path.parents[2])}")
        return
    previous = None
    if path.exists():
        if not args.reason:
            raise SystemExit(f"{path} exists. Re-freezing needs --reason (it is written into the manifest).")
        previous = json.loads(path.read_text(encoding="utf-8"))

    subsets = {}
    for d in cfg["directions"]:
        direction = Direction(d["src"], d["tgt"])
        ids = load_testset(cfg, "ntrex", direction).ids
        subsets[direction.key] = {
            "calibration_ids": calibration_ids(cfg, ids, direction),
            "judge_ids": judge_ids(cfg, ids, direction, args.judge_items),
        }
    raw = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(RAW_DIR.glob("*")) if p.is_file()}
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = None
    manifest = {
        "frozen_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "frozen_before_outputs_of": "the announced NLLB-200 baseline (Hugging Face transformers) and every later system",
        "git_commit_at_freeze": commit,
        "seed": cfg["project"]["seed"],
        "dev_items_excluded": int(cfg["data"]["dev_size"]),
        "ntrex_source": cfg["data"]["ntrex_base_url"],
        "ntrex_raw_sha256": raw,
        "testsets": frozen_entries(cfg),
        "subsets": subsets,
        "calibration_size": int(cfg["data"]["calibration_size"]),
        "judge_items_per_direction": args.judge_items,
    }
    if previous:
        manifest["refrozen"] = {"reason": args.reason, "previous_frozen_utc": previous.get("frozen_utc")}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for key, e in manifest["testsets"].items():
        print(f"{key:32s} {e['n']:5d} items  sha256 {e['sha256'][:16]}…")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
