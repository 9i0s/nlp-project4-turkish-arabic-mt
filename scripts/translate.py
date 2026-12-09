"""Translate held-out test sets with every route (direct, pivot through English, oracle pivot).

    python scripts/translate.py --system nllb600m --direction tur_Latn-arb_Arab
    python scripts/translate.py --system nllb600m --direction tur_Latn-arb_Arab --limit 8          # smoke test
    python scripts/translate.py --system m2m418m --direction arb_Arab-tur_Latn --shard 1/2        # one runner
    python scripts/translate.py --system claude_haiku --direction tur_Latn-arb_Arab               # needs ANTHROPIC_API_KEY
"""
import argparse
import time

import _bootstrap  # noqa: F401

from mt4.config import Direction, load_config
from mt4.data import load_testset
from mt4.translate import make_translator, run_routes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--system", required=True)
    ap.add_argument("--direction", required=True, help="e.g. tur_Latn-arb_Arab")
    ap.add_argument("--testsets", default="ntrex,challenge")
    ap.add_argument("--routes", default=None, help="comma list; default from config")
    ap.add_argument("--limit", type=int, default=0, help="first N segments only (smoke tests)")
    ap.add_argument("--shard", default="", help="i/n: translate contiguous shard i of n")
    ap.add_argument("--backend", default="auto", choices=["auto", "ct2", "hf"])
    args = ap.parse_args()

    cfg = load_config()
    direction = Direction.parse(args.direction)
    routes = args.routes.split(",") if args.routes else cfg["routes"]
    t0 = time.time()
    translator = make_translator(cfg, args.system, args.backend)
    print(f"[{args.system}] model ready in {time.time() - t0:.0f}s ({translator.describe()})")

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
        print(f"[{args.system}] {name} {direction.key}: {len(ts)} segments {part}")
        run_routes(cfg, translator, args.system, ts, routes, part=part)
    print(f"[{args.system}] done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
