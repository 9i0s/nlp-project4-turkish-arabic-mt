"""Inspect truncation: token lengths of every frozen source and saved output against the decoding caps.

    python scripts/inspect_lengths.py [--revision f8d333a098d19b4fd9a8b18f94170487ad3f821d]

The lecture's baseline code caps generation ("the token cap is a design choice; inspect truncation on long
examples"). This loads only the NLLB tokenizer at the revision the runs used and counts tokens for the sources
(input cap `decoding.max_input_tokens`) and for every saved output: direct, the English pivot string, pivot and
the adapter (cap `decoding.max_new_tokens`, which also counts the forced language token and the end token).
Writes results/lengths.json.
"""
import argparse
import json

import _bootstrap  # noqa: F401

from mt4.config import load_config, results_dir
from mt4.data import load_testset
from mt4.config import directions
from mt4.analysis import has_loop

REVISION = "f8d333a098d19b4fd9a8b18f94170487ad3f821d"     # the commit every baseline run resolved to


def stats(lengths, cap, near):
    s = sorted(lengths)
    return {"n": len(s), "max": s[-1], "p99": s[int(0.99 * (len(s) - 1))], "median": s[len(s) // 2],
            "cap": cap, f"at_least_{near}": sum(x >= near for x in s)}


def main():
    from transformers import AutoTokenizer
    ap = argparse.ArgumentParser()
    ap.add_argument("--revision", default=REVISION)
    args = ap.parse_args()
    cfg = load_config()
    in_cap, out_cap = int(cfg["decoding"]["max_input_tokens"]), int(cfg["decoding"]["max_new_tokens"])
    tok = AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M", revision=args.revision)
    out = {"tokenizer": f"facebook/nllb-200-distilled-600M @ {args.revision}", "max_input_tokens": in_cap,
           "max_new_tokens": out_cap, "note": "output length = content tokens + 2 (forced language token and end "
           "token); an output at the cap may have been cut off", "sets": {}}
    for d in directions(cfg):
        for name in ("ntrex", "challenge"):
            ts = load_testset(cfg, name, d)
            key = f"{name}:{d.key}"
            tok.src_lang = d.src
            src_len = [len(tok(s).input_ids) for s in ts.src]
            entry = {"source": stats(src_len, in_cap, in_cap)}
            for system, files in (("nllb600m", ("direct", "pivot_en", "pivot")), ("nllb600m_adapter", ("direct",))):
                folder = results_dir() / "translations" / system / name / d.key
                for f in files:
                    path = folder / f"{f}.txt"
                    if not path.exists():
                        continue
                    lines = path.read_text(encoding="utf-8").split("\n")[:len(ts.src)]
                    lens = [len(tok(x, add_special_tokens=False).input_ids) + 2 for x in lines]
                    entry[f"{system}/{f}"] = stats(lens, out_cap, out_cap)
                    entry[f"{system}/{f}"]["at_cap"] = [
                        {"id": ts.ids[i], "source_tokens": src_len[i], "repetition_loop": has_loop(lines[i])}
                        for i, n in enumerate(lens) if n >= out_cap]
            out["sets"][key] = entry
            worst = max(v["max"] for k, v in entry.items() if k != "source")
            at_cap = [x for k, v in entry.items() if k != "source" for x in v["at_cap"]]
            print(f"{key}: longest source {entry['source']['max']} tokens (cap {in_cap}); longest output {worst} "
                  f"tokens (cap {out_cap}); {len(at_cap)} outputs at the cap, "
                  f"{sum(x['repetition_loop'] for x in at_cap)} of them repetition loops")
    (results_dir() / "lengths.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
