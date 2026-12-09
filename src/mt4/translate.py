"""Translation with the announced baseline method, and the two routes.

Baseline (professor's announcement, 9 Dec 2026, "Baseline methods"):
  * Model: facebook/nllb-200-distilled-600M from Hugging Face. One many-to-many checkpoint runs both
    routes, so the route is the only thing that changes.
  * Language tags: NLLB language-and-script codes. The source code is set on the tokenizer
    (`tokenizer.src_lang`) and the target code is forced as the first generated token
    (`forced_bos_token_id`), e.g. tur_Latn -> arb_Arab.
  * Direct route: one call, source -> target.
  * Pivot route: two calls with the same checkpoint, source -> eng_Latn, then eng_Latn -> target. The
    English string is saved (pivot_en.txt) so we can see which step made an error.
  * Decoding: beam search with 4 beams, the same for both routes. Decoding settings, seed and date are
    recorded for every run (results/translations/<system>/<testset>/<direction>/meta.json and
    results/RUN_RECORDS.md).

Bonus system: the same checkpoint with our LoRA adapter merged in (see scripts/train_adapter.py).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import platform
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable

from .config import ROOT, Direction, translation_path
from .data import TestSet, manifest_digest
from .io_utils import read_lines, write_json, write_lines


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_lines(lines: list[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


# =========================================================================== backends

class Translator(ABC):
    name: str = "base"

    @abstractmethod
    def translate(self, texts: list[str], src: str, tgt: str) -> list[str]:
        """Translate a list of segments from internal language code `src` to `tgt`."""

    def describe(self) -> dict:
        return {"backend": self.name}


class HFTranslator(Translator):
    """NLLB-200 through Hugging Face transformers + PyTorch, exactly as in the announcement."""

    name = "transformers"

    def __init__(self, cfg: dict, system: str):
        import torch
        import transformers
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self.cfg = cfg
        self.system = system
        spec = cfg["systems"][system]
        self.spec = spec
        self.hf_name = spec["hf_name"]
        self.revision = spec.get("revision", "main")
        self.family = spec["family"]
        self.dec = cfg["decoding"]
        self.seed = int(cfg["project"]["seed"])
        self.torch = torch

        threads = int(os.environ.get("MT4_THREADS", os.cpu_count() or 2))
        torch.set_num_threads(threads)
        torch.manual_seed(self.seed)
        self.threads = threads
        dtype = getattr(torch, self.dec.get("dtype", "float32"))

        self.tokenizer = AutoTokenizer.from_pretrained(self.hf_name, revision=self.revision)
        model = AutoModelForSeq2SeqLM.from_pretrained(self.hf_name, revision=self.revision, torch_dtype=dtype)
        self.commit = getattr(model.config, "_commit_hash", None)
        self.adapter = spec.get("adapter")
        self.adapter_info = None
        if self.adapter:
            from peft import PeftModel

            adapter_dir = ROOT / self.adapter
            model = PeftModel.from_pretrained(model, str(adapter_dir)).merge_and_unload()
            info = adapter_dir / "training_record.json"
            self.adapter_info = json.loads(info.read_text()) if info.exists() else {"path": self.adapter}
        self.model = model.eval()
        self.versions = {"transformers": transformers.__version__, "torch": torch.__version__}

    # -- the announced recipe ------------------------------------------------------------
    def _code(self, code: str) -> str:
        return self.cfg["languages"][code][self.family]          # NLLB codes: tur_Latn, arb_Arab, eng_Latn

    def generation_kwargs(self, tgt: str) -> dict:
        return {
            "forced_bos_token_id": self.tokenizer.convert_tokens_to_ids(self._code(tgt)),
            "num_beams": int(self.dec["num_beams"]),
            "do_sample": False,
            "num_return_sequences": 1,
            "max_new_tokens": int(self.dec["max_new_tokens"]),
        }

    def translate(self, texts: list[str], src: str, tgt: str, n_best: int = 1):
        self.tokenizer.src_lang = self._code(src)                # source code set on the tokenizer
        kwargs = self.generation_kwargs(tgt)                     # target code forced as first token
        if n_best > 1:
            kwargs["num_return_sequences"] = n_best
        out: list = [("" if n_best == 1 else [""] * n_best)] * len(texts)
        out = list(out)
        order = sorted((i for i in range(len(texts)) if texts[i].strip()), key=lambda i: len(texts[i]))
        bs = int(self.dec["batch_size"])
        for start in range(0, len(order), bs):
            idx = order[start:start + bs]
            enc = self.tokenizer([texts[i] for i in idx], return_tensors="pt", padding=True, truncation=True,
                                 max_length=int(self.dec["max_input_tokens"]))
            with self.torch.inference_mode():
                gen = self.model.generate(**enc, **kwargs)
            dec = [t.strip() for t in self.tokenizer.batch_decode(gen, skip_special_tokens=True)]
            for k, i in enumerate(idx):
                out[i] = dec[k] if n_best == 1 else dec[k * n_best:(k + 1) * n_best]
        return out

    def describe(self) -> dict:
        gc = self.model.generation_config.to_dict()
        keep = ("num_beams", "length_penalty", "early_stopping", "no_repeat_ngram_size", "repetition_penalty",
                "max_length", "do_sample", "decoder_start_token_id")
        return {
            "backend": self.name, "hf_name": self.hf_name, "revision_requested": self.revision,
            "revision_commit": self.commit, "adapter": self.adapter_info, "dtype": self.dec.get("dtype", "float32"),
            "device": "cpu", "threads": self.threads, "seed": self.seed, **self.versions,
            "tokenizer": "tokenizer.src_lang = <source NLLB code>",
            "generate_kwargs": {k: v for k, v in self.generation_kwargs("arb_Arab").items() if k != "forced_bos_token_id"}
            | {"forced_bos_token_id": "<target NLLB code>"},
            "model_generation_config_defaults": {k: gc.get(k) for k in keep},
            "batch_size": int(self.dec["batch_size"]), "max_input_tokens": int(self.dec["max_input_tokens"]),
        }


class ClaudeTranslator(Translator):
    """LLM translation through the Anthropic API, used only in the bonus experiments."""

    name = "anthropic"

    def __init__(self, model: str = "claude-haiku-5-5", varieties: dict | None = None):
        import anthropic

        self.model = model
        self.varieties = varieties or {}
        self.client = anthropic.Anthropic(max_retries=8, timeout=120)

    def request(self, prompt: str, schema: dict, max_tokens: int = 4096) -> dict:
        return dict(model=self.model, max_tokens=max_tokens, messages=[{"role": "user", "content": prompt}],
                    output_config={"format": {"type": "json_schema", "schema": schema}})

    def complete_json(self, prompt: str, schema: dict, max_tokens: int = 4096) -> dict:
        for attempt in range(3):
            resp = self.client.messages.create(**self.request(prompt, schema, max_tokens))
            if resp.stop_reason == "max_tokens":
                max_tokens *= 2
                continue
            text = next((b.text for b in resp.content if b.type == "text"), "")
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                continue
        raise RuntimeError("no valid JSON after 3 attempts")

    def translate(self, texts: list[str], src: str, tgt: str) -> list[str]:
        schema = {"type": "object", "properties": {"translation": {"type": "string"}},
                  "required": ["translation"], "additionalProperties": False}
        out = []
        for t in texts:
            prompt = (f"Translate this {self.varieties.get(src, src)} text into {self.varieties.get(tgt, tgt)}. "
                      "Keep personal names as names (transliterate them), keep numbers exact.\n\n" + t)
            out.append(self.complete_json(prompt, schema)["translation"].strip())
        return out

    def describe(self) -> dict:
        return {"backend": self.name, "model": self.model}


def make_translator(cfg: dict, system: str) -> Translator:
    return HFTranslator(cfg, system)


# =========================================================================== routes

def _done(path: Path, n: int) -> bool:
    return path.exists() and len(read_lines(path)) == n


def run_routes(cfg: dict, translator: Translator, system: str, ts: TestSet, routes: list[str],
               part: str = "", log: Callable[[str], None] = print) -> dict:
    """Translate one test set with every route. Existing complete outputs are reused (resume)."""
    d: Direction = ts.direction
    pivot = cfg["pivot"]
    n = len(ts)
    timings: dict[str, float] = {}
    started = utc_now()

    def out(route: str) -> Path:
        p = translation_path(system, ts.name, d, route)
        return p.with_name(p.stem + part + p.suffix) if part else p

    def step(route: str, texts: list[str], src: str, tgt: str) -> list[str]:
        path = out(route)
        if _done(path, n):
            log(f"  {route}: reuse {path.relative_to(ROOT)}")
            return read_lines(path)
        t0 = time.time()
        hyps = translator.translate(texts, src, tgt)
        timings[route] = round(time.time() - t0, 2)
        write_lines(path, hyps)
        log(f"  {route}: {n} segments in {timings[route]:.1f}s ({n / max(timings[route], 1e-9):.2f} seg/s)", )
        return hyps

    outputs = {}
    if "direct" in routes:
        outputs["direct"] = step("direct", ts.src, d.src, d.tgt)                   # one call
    if "pivot" in routes:
        outputs["pivot_en"] = step("pivot_en", ts.src, d.src, pivot)               # call 1: source -> English
        outputs["pivot"] = step("pivot", outputs["pivot_en"], pivot, d.tgt)        # call 2: English -> target

    meta = {
        "system": system, "testset": ts.name, "direction": d.key, "segments": n, "part": part,
        "first_item": ts.ids[0] if ts.ids else None, "last_item": ts.ids[-1] if ts.ids else None,
        "routes": routes, "seconds": timings, "started_utc": started, "finished_utc": utc_now(),
        "git_commit": os.environ.get("GITHUB_SHA"), "github_run": os.environ.get("GITHUB_RUN_ID"),
        "runner": {"os": platform.platform(), "cpu_count": os.cpu_count(), "python": platform.python_version()},
        "frozen_manifest_sha256": manifest_digest(cfg),
        "output_sha256": {r: sha256_lines(h) for r, h in outputs.items()},
        **translator.describe(),
    }
    write_json(out("meta").with_suffix(".json"), meta)
    return meta
