"""Translate the frozen held-out items with every route of a system (announced baseline method).

    python scripts/translate.py --system nllb600m --direction tur_Latn-arb_Arab
    python scripts/translate.py --system nllb600m --direction tur_Latn-arb_Arab --limit 8      # smoke test
    python scripts/translate.py --system nllb600m --direction arb_Arab-tur_Latn --shard 3/8    # one runner
    python scripts/translate.py --system nllb600m_adapter --direction tur_Latn-arb_Arab        # bonus model

Routes come from config.yaml (`systems.<name>.routes`): the baseline runs direct and pivot, the adapter
model runs direct. Every run first checks the frozen manifest and writes a run record (meta.json).
"""
import argparse
import time

import _bootstrap  # noqa: F401

from mt4.config import Direction, load_config
from mt4.data import load_testset, verify_frozen
from mt4.translate import make_translator, run_routes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--system", required=True)
    ap.add_argument("--direction", required=True, help="e.g. tur_Latn-arb_Arab")
    ap.add_argument("--testsets", default="ntrex,challenge")
    ap.add_argument("--routes", default=None, help="comma list; default from config")
    ap.add_argument("--limit", type=int, default=0, help="first N segments only (smoke tests)")
    ap.add_argument("--shard", default="", help="i/n: translate contiguous shard i of n")
    args = ap.parse_args()

    cfg = load_config()
    manifest = verify_frozen(cfg)
    print(f"frozen held-out items verified (frozen {manifest['frozen_utc']})")
    direction = Direction.parse(args.direction)
    spec = cfg["systems"][args.system]
    routes = args.routes.split(",") if args.routes else spec.get("routes", cfg["routes"])
    t0 = time.time()
    translator = make_translator(cfg, args.system)
    print(f"[{args.system}] model ready in {time.time() - t0:.0f}s: {translator.describe()}", flush=True)

    for name in args.testsets.split(","):
        ts = load_testset(cfg, name, direction).head(args.limit)
        part = ""
        if args.shard:
            i, n = map(int, args.shard.split("/"))
            if n > 1:
                if name == "challenge" and i != 1:
                    continue                      # small set: the first shard does it whole
                if name != "challenge":
                    ts = ts.shard(i, n)
                    part = f".part{i}of{n}"
        print(f"[{args.system}] {name} {direction.key}: {len(ts)} segments {part} routes={routes}", flush=True)
        run_routes(cfg, translator, args.system, ts, routes, part=part, log=lambda m: print(m, flush=True))
    print(f"[{args.system}] done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
