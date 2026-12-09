"""Print the GitHub Actions job matrix: neural system x direction x shard.

    python scripts/ci_matrix.py --shards 2   ->  matrix={"include": [...]}
"""
import argparse
import json

import _bootstrap  # noqa: F401

from mt4.config import load_config


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shards", type=int, default=2)
    ap.add_argument("--systems", default="")
    args = ap.parse_args()
    cfg = load_config()
    wanted = set(filter(None, args.systems.split(",")))
    include = []
    for s, spec in cfg["systems"].items():
        if spec["family"] != "nllb":
            continue
        if (wanted and s not in wanted) or (not wanted and spec.get("role") != "baseline"):
            continue
        for d in cfg["directions"]:
            for i in range(1, args.shards + 1):
                include.append({"system": s, "direction": f"{d['src']}-{d['tgt']}",
                                "shard": f"{i}/{args.shards}", "shard_id": f"{i}of{args.shards}"})
    print("matrix=" + json.dumps({"include": include}))


if __name__ == "__main__":
    main()
