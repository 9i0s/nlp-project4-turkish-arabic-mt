"""Bonus "Train your own tagged model": a small adapter on a frozen many-to-many model, as the FARABI
team did for Arabic. We freeze facebook/nllb-200-distilled-600M and train LoRA adapters on Turkish-Arabic
parallel text in both directions, with NLLB's source and target language tags, then compare the result
with the NLLB baseline on the frozen held-out items (scripts/translate.py --system nllb600m_adapter).

    python scripts/train_adapter.py --minutes 290

Data: TED2020 Turkish-Arabic from OPUS (human translations of TED talk subtitles; Reimers & Gurevych 2020,
CC BY-NC-ND 4.0 for research). Pairs that overlap the frozen test items are removed. Validation: the NTREX
dev lines (excluded from the frozen test set).
Writes adapters/nllb600m-tr-ar-lora/ (adapter weights + training_record.json + training_log.jsonl).
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import math
import os
import random
import re
import time
import urllib.request
import zipfile
from pathlib import Path

import _bootstrap  # noqa: F401

from mt4.config import ROOT, Direction, load_config
from mt4.data import load_testset

OUT = ROOT / "adapters" / "nllb600m-tr-ar-lora"
SOURCES = [
    ("TED2020 v1", "https://object.pouta.csc.fi/OPUS-TED2020/v1/moses/ar-tr.txt.zip"),
    ("Tatoeba v2023-04-12", "https://object.pouta.csc.fi/OPUS-Tatoeba/v2023-04-12/moses/ar-tr.txt.zip"),
]
ARABIC = re.compile(r"[؀-ۿ]")
LATIN = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşü]")


def utc():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def download_pairs(max_pairs: int, seed: int, banned: set[str]):
    pairs, used = [], []
    for name, url in SOURCES:
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
        except Exception as exc:                                  # noqa: BLE001
            print(f"skip {name}: {exc}")
            continue
        ar_name = next(n for n in z.namelist() if n.endswith(".ar"))
        tr_name = next(n for n in z.namelist() if n.endswith(".tr"))
        ar = z.read(ar_name).decode("utf-8").splitlines()
        tr = z.read(tr_name).decode("utf-8").splitlines()
        kept = 0
        seen = set()
        for a, t in zip(ar, tr):
            a, t = a.strip(), t.strip()
            if not a or not t or (a, t) in seen:
                continue
            if a in banned or t in banned:
                continue
            wa, wt = len(a.split()), len(t.split())
            if not (3 <= wa <= 45 and 3 <= wt <= 45) or not (0.5 <= len(a) / max(len(t), 1) <= 2.0):
                continue
            if len(ARABIC.findall(a)) < 0.6 * len(a.replace(" ", "")) or LATIN.search(a):
                continue
            if len(LATIN.findall(t)) < 0.6 * len(t.replace(" ", "")):
                continue
            seen.add((a, t))
            pairs.append({"tr": t, "ar": a, "source": name})
            kept += 1
        used.append({"name": name, "url": url, "raw_pairs": len(ar), "kept_after_filters": kept})
        print(f"{name}: {len(ar)} raw pairs, {kept} kept")
        if len(pairs) >= max_pairs * 3:
            break
    random.Random(seed).shuffle(pairs)
    return pairs[:max_pairs], used


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--minutes", type=float, default=290, help="training time budget")
    ap.add_argument("--max-pairs", type=int, default=60000)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--eval-every", type=int, default=150)
    ap.add_argument("--eval-items", type=int, default=40, help="NTREX dev lines per direction for validation")
    args = ap.parse_args()

    import torch
    import transformers
    from peft import LoraConfig, get_peft_model
    from sacrebleu.metrics import CHRF
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    cfg = load_config()
    seed = int(cfg["project"]["seed"])
    random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(os.cpu_count() or 2)
    spec = cfg["systems"]["nllb600m"]
    started = utc()
    t_start = time.time()

    # ---- data (no overlap with the frozen held-out items)
    banned = set()
    for d in cfg["directions"]:
        direction = Direction(d["src"], d["tgt"])
        for name in ("ntrex", "challenge"):
            ts = load_testset(cfg, name, direction)
            banned.update(s.strip() for s in ts.src)
            banned.update(s.strip() for s in ts.ref)
    pairs, sources = download_pairs(args.max_pairs, seed, banned)
    if len(pairs) < 2000:
        raise SystemExit(f"only {len(pairs)} training pairs; stopping")
    print(f"training pairs: {len(pairs)}")

    tok = AutoTokenizer.from_pretrained(spec["hf_name"], revision=spec.get("revision", "main"))
    base = AutoModelForSeq2SeqLM.from_pretrained(spec["hf_name"], revision=spec.get("revision", "main"),
                                                 torch_dtype=torch.float32)
    commit = getattr(base.config, "_commit_hash", None)
    lora = LoraConfig(task_type="SEQ_2_SEQ_LM", r=args.rank, lora_alpha=2 * args.rank, lora_dropout=0.05,
                      bias="none", target_modules=["q_proj", "k_proj", "v_proj", "out_proj", "fc1", "fc2"])
    model = get_peft_model(base, lora)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"trainable {trainable:,} of {total:,} parameters ({trainable / total:.2%}); the base model stays frozen")

    codes = {"tr": "tur_Latn", "ar": "arb_Arab"}

    def encode(batch, src, tgt):
        tok.src_lang, tok.tgt_lang = codes[src], codes[tgt]
        enc = tok([b[src] for b in batch], text_target=[b[tgt] for b in batch], padding=True, truncation=True,
                  max_length=96, return_tensors="pt")
        enc["labels"][enc["labels"] == tok.pad_token_id] = -100
        return enc

    # validation: NTREX dev lines, both directions, same decoding as the baseline (4 beams)
    chrf = CHRF(word_order=2)
    dev = {}
    for d in cfg["directions"]:
        direction = Direction(d["src"], d["tgt"])
        ts = load_testset(cfg, "ntrex_dev", direction)
        dev[direction.key] = (ts.src[:args.eval_items], ts.ref[:args.eval_items], direction)

    def evaluate():
        model.eval()
        scores = {}
        with torch.inference_mode():
            for key, (src, ref, direction) in dev.items():
                tok.src_lang = direction.src
                hyps = []
                for i in range(0, len(src), 8):
                    enc = tok(src[i:i + 8], return_tensors="pt", padding=True, truncation=True, max_length=400)
                    gen = model.generate(**enc, forced_bos_token_id=tok.convert_tokens_to_ids(direction.tgt),
                                         num_beams=4, max_new_tokens=256)
                    hyps += tok.batch_decode(gen, skip_special_tokens=True)
                scores[key] = round(chrf.corpus_score(hyps, [ref]).score, 2)
        model.train()
        return scores

    log = []
    OUT.mkdir(parents=True, exist_ok=True)
    log_path = OUT / "training_log.jsonl"
    log_path.write_text("", encoding="utf-8")

    def record(entry):
        entry["elapsed_min"] = round((time.time() - t_start) / 60, 1)
        log.append(entry)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        print(json.dumps(entry), flush=True)

    baseline_dev = evaluate()
    record({"step": 0, "dev_chrf": baseline_dev, "note": "frozen NLLB baseline, no adapter"})
    best = sum(baseline_dev.values())
    best_step = 0
    selected_dev = baseline_dev

    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=0.0)
    # length-bucketed batches, alternating directions (tagged many-to-many for the pair)
    order = sorted(range(len(pairs)), key=lambda i: len(pairs[i]["tr"]))
    batches = [order[i:i + args.batch] for i in range(0, len(order), args.batch)]
    random.shuffle(batches)
    budget = args.minutes * 60
    est_steps = max(200, int(budget / 20))
    warmup = 50
    step, seen, running = 0, 0, None
    model.train()
    done = False
    epoch = 0
    while not done:
        epoch += 1
        for b in batches:
            for src, tgt in (("tr", "ar"), ("ar", "tr")):
                if time.time() - t_start > budget:
                    done = True
                    break
                step += 1
                lr = args.lr * min(1.0, step / warmup) * max(0.1, 1 - step / est_steps)
                for g in opt.param_groups:
                    g["lr"] = lr
                enc = encode([pairs[i] for i in b], src, tgt)
                loss = model(**enc).loss
                loss.backward()
                torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
                opt.step()
                opt.zero_grad(set_to_none=True)
                seen += len(b)
                running = loss.item() if running is None else 0.98 * running + 0.02 * loss.item()
                if step % 25 == 0:
                    print(f"step {step} epoch {epoch} loss {running:.3f} lr {lr:.2e} pairs {seen} "
                          f"{(time.time() - t_start) / 60:.0f} min", flush=True)
                if step % args.eval_every == 0:
                    scores = evaluate()
                    total_score = sum(scores.values())
                    improved = total_score > best
                    record({"step": step, "pairs_seen": seen, "loss": round(running, 4), "dev_chrf": scores,
                            "best": improved})
                    if improved:
                        best, best_step, selected_dev = total_score, step, scores
                        model.save_pretrained(str(OUT))
            if done:
                break
    final = evaluate()
    record({"step": step, "pairs_seen": seen, "loss": round(running or 0, 4), "dev_chrf": final, "final": True})
    if sum(final.values()) > best:
        best, best_step, selected_dev = sum(final.values()), step, final
        model.save_pretrained(str(OUT))
    if best_step == 0:
        model.save_pretrained(str(OUT))          # nothing beat the baseline on dev: keep the last adapter anyway
        best_step, selected_dev = step, final
    record_json = {
        "name": "nllb600m-tr-ar-lora",
        "base_model": f"{spec['hf_name']} @ {commit}",
        "method": "LoRA adapters on a frozen NLLB-200 (FARABI-style: frozen multilingual model + small adapter)",
        "tags": "tokenizer.src_lang / tgt_lang = tur_Latn, arb_Arab; target tag is the first label token",
        "directions": "Turkish -> Arabic and Arabic -> Turkish, alternating batches",
        "lora": {"r": args.rank, "alpha": 2 * args.rank, "dropout": 0.05,
                 "modules": ["q_proj", "k_proj", "v_proj", "out_proj", "fc1", "fc2"]},
        "trainable_parameters": trainable, "total_parameters": total,
        "data": sources, "training_pairs": len(pairs),
        "filters": "3-45 words per side, char ratio 0.5-2, script checks, deduplicated, no overlap with frozen test items",
        "optimizer": f"AdamW lr {args.lr} (warm-up {warmup} steps, linear decay over {est_steps} steps with a floor "
                     f"at 10%), batch {args.batch} pairs, grad-clip 1.0",
        "steps": step, "pairs_seen": seen, "epochs_started": epoch, "selected_step": best_step,
        "selection": f"best total chrF++ on {args.eval_items} NTREX dev lines per direction (4 beams)",
        "dev_chrf_baseline": baseline_dev, "dev_chrf_final_step": final, "dev_chrf_selected": selected_dev,
        "seed": seed, "started_utc": started, "finished_utc": utc(),
        "hardware": f"GitHub Actions ubuntu-latest, {os.cpu_count()} CPU, float32",
        "versions": {"torch": torch.__version__, "transformers": transformers.__version__},
    }
    (OUT / "training_record.json").write_text(json.dumps(record_json, indent=1), encoding="utf-8")
    print(json.dumps(record_json, indent=1))


if __name__ == "__main__":
    main()
