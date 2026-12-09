"""Convert the Hugging Face checkpoints to CTranslate2 int8 once (CI caches the result in models/).

    python scripts/convert_models.py [--systems nllb600m,m2m418m]
"""
import argparse
import time

import _bootstrap  # noqa: F401

from mt4.config import load_config
from mt4.translate import MODELS_DIR, ensure_ct2_model


def main():
    cfg = load_config()
    neural = [s for s, v in cfg["systems"].items() if v["family"] in ("nllb", "m2m100")]
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", default=",".join(neural))
    args = ap.parse_args()
    quant = cfg["decoding"].get("compute_type", "int8")
    for s in args.systems.split(","):
        t0 = time.time()
        out = MODELS_DIR / f"{s}-ct2-{quant}"
        ensure_ct2_model(cfg["systems"][s]["hf_name"], out, quant)
        size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file()) / 1e6
        print(f"{s}: {out} ({size:.0f} MB) in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
