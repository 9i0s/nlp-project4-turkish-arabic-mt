"""Cross-group probe runner: NLLB-200 distilled 600M (the announced baseline), direct vs English pivot,
on any NLLB language pair.

    python crossgroup/run_probes.py --probes probes.jsonl --src tur_Latn --tgt arb_Arab [--model facebook/nllb-200-distilled-600M]

Probe format: see crossgroup/README.md. Prints per-category pass counts for both routes, the English of
the pivot, and every failed check. Writes <probes>.results.json next to the probe file.
"""
import argparse
import json
import re
import unicodedata
from collections import defaultdict


def fold(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي").lower()


def numbers(text):
    digits = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    return {float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", text.translate(digits))}


def check(probe, hyp):
    c, h, fails = probe.get("checks", {}), fold(hyp), []
    for group in c.get("must_contain_any", []):
        if not any(fold(w) in h for w in group):
            fails.append(f"missing one of {group}")
    for w in c.get("must_not_contain", []):
        if fold(w) in h:
            fails.append(f"contains '{w}'")
    for n in c.get("numbers", []):
        if float(n) not in numbers(hyp):
            fails.append(f"number {n} lost")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probes", required=True)
    ap.add_argument("--src", required=True, help="NLLB code, e.g. tur_Latn")
    ap.add_argument("--tgt", required=True, help="NLLB code, e.g. arb_Arab")
    ap.add_argument("--model", default="facebook/nllb-200-distilled-600M")
    args = ap.parse_args()
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.model).eval()

    def translate(texts, src, tgt):
        tok.src_lang = src
        out = []
        for i in range(0, len(texts), 8):
            enc = tok(texts[i:i + 8], return_tensors="pt", padding=True, truncation=True, max_length=400)
            with torch.inference_mode():
                gen = model.generate(**enc, forced_bos_token_id=tok.convert_tokens_to_ids(tgt), num_beams=4, max_new_tokens=256)
            out += [t.strip() for t in tok.batch_decode(gen, skip_special_tokens=True)]
        return out

    probes = [json.loads(line) for line in open(args.probes, encoding="utf-8") if line.strip()]
    srcs = [p["src"] for p in probes]
    direct = translate(srcs, args.src, args.tgt)
    english = translate(srcs, args.src, "eng_Latn")
    pivot = translate(english, "eng_Latn", args.tgt)
    table = defaultdict(lambda: {"direct": 0, "pivot": 0, "n": 0})
    results = []
    for p, d, e, v in zip(probes, direct, english, pivot):
        fd, fp = check(p, d), check(p, v)
        t = table[p.get("category", "other")]
        t["n"] += 1
        t["direct"] += not fd
        t["pivot"] += not fp
        results.append({"id": p.get("id"), "category": p.get("category"), "src": p["src"], "direct": d, "english": e,
                        "pivot": v, "direct_failures": fd, "pivot_failures": fp, "context_needed": p.get("context_needed")})
    print(f"{'category':20s} {'n':>3s} {'direct':>7s} {'pivot':>7s}")
    for cat, t in sorted(table.items()):
        print(f"{cat:20s} {t['n']:3d} {t['direct']:7d} {t['pivot']:7d}")
    for r in results:
        if r["direct_failures"] or r["pivot_failures"]:
            print(f"\n{r['id']} [{r['category']}] {r['src']}\n  direct : {r['direct']}  {r['direct_failures']}"
                  f"\n  English: {r['english']}\n  pivot  : {r['pivot']}  {r['pivot_failures']}")
    with open(args.probes + ".results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
