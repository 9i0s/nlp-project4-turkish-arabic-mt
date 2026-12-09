"""Download NTREX-128 and build the held-out test sets (+ check the challenge sets).

    python scripts/prepare_data.py
"""
import _bootstrap  # noqa: F401

from mt4.config import load_config
from mt4.data import build_testsets

if __name__ == "__main__":
    sizes = build_testsets(load_config())
    for name, n in sizes.items():
        print(f"{name:32s} {n:5d} segments")
