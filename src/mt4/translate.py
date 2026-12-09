"""Translation backends and the three routes.

Routes (same model, same decoding settings, same held-out messages):
  direct : src -> tgt                         one pass
  pivot  : src -> English -> tgt              two passes; the English is machine output (saved as pivot_en.txt)
  oracle : human English -> tgt               the pivot's second leg fed with the NTREX English original;
                                              pivot vs oracle isolates the damage done by the first leg

Multilingual models choose the destination with a target-language tag, exactly the mechanism from
the lecture (slide "Tell a multilingual model the destination"): NLLB forces `arb_Arab` / `tur_Latn`
as the first decoder token, M2M100 forces `__ar__` / `__tr__`.
"""
from __future__ import annotations

import json
import os
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable

from .config import ROOT, Direction, translation_path
from .data import TestSet
from .io_utils import read_lines, write_json, write_lines

MODELS_DIR = ROOT / "models"


# =========================================================================== backends

class Translator(ABC):
    name: str = "base"

    @abstractmethod
    def translate(self, texts: list[str], src: str, tgt: str) -> list[str]:
        """Translate a list of segments from internal language code `src` to `tgt`."""

    def describe(self) -> dict:
        return {"backend": self.name}


def _lang_code(cfg: dict, family: str, code: str) -> str:
    return cfg["languages"][code][family]


class _SeqToSeqBase(Translator):
    """Shared tokenizer logic for NLLB and M2M100."""

    def __init__(self, cfg: dict, system: str):
        from transformers import AutoTokenizer

        self.cfg = cfg
        self.system = system
        spec = cfg["systems"][system]
        self.hf_name = spec["hf_name"]
        self.family = spec["family"]
        self.decoding = cfg["decoding"]
        self.tokenizer = AutoTokenizer.from_pretrained(self.hf_name)

    def _set_src(self, code: str) -> None:
        self.tokenizer.src_lang = _lang_code(self.cfg, self.family, code)

    def _target_token(self, code: str) -> str:
        lang = _lang_code(self.cfg, self.family, code)
        if self.family == "m2m100":
            return self.tokenizer.get_lang_token(lang)       # "__ar__"
        return lang                                           # NLLB: "arb_Arab"

    @staticmethod
    def _order(texts: list[str]) -> list[int]:
        # sort by length so each batch holds similar lengths (less padding, faster)
        return sorted(range(len(texts)), key=lambda i: len(texts[i]))


class CT2Translator(_SeqToSeqBase):
    """CTranslate2 int8 inference: ~3-4x faster than PyTorch on the 2-core GitHub runners."""

    name = "ctranslate2"

    def __init__(self, cfg: dict, system: str):
        super().__init__(cfg, system)
        import ctranslate2

        quant = cfg["decoding"].get("compute_type", "int8")
        self.model_dir = MODELS_DIR / f"{system}-ct2-{quant}"
        ensure_ct2_model(self.hf_name, self.model_dir, quant)
        threads = int(os.environ.get("MT4_THREADS", os.cpu_count() or 2))
        self.translator = ctranslate2.Translator(
            str(self.model_dir), device="cpu", compute_type=quant, inter_threads=1, intra_threads=threads)

    def translate(self, texts: list[str], src: str, tgt: str) -> list[str]:
        self._set_src(src)
        prefix = self._target_token(tgt)
        out = [""] * len(texts)
        order = [i for i in self._order(texts) if texts[i].strip()]
        bs = int(self.decoding["batch_size"])
        for start in range(0, len(order), bs):
            idx = order[start:start + bs]
            batch_tokens = []
            for i in idx:
                ids = self.tokenizer.encode(texts[i], truncation=True, max_length=400)
                batch_tokens.append(self.tokenizer.convert_ids_to_tokens(ids))
            results = self.translator.translate_batch(
                batch_tokens,
                target_prefix=[[prefix]] * len(idx),
                beam_size=int(self.decoding["beam_size"]),
                max_decoding_length=int(self.decoding["max_decoding_length"]),
            )
            for i, res in zip(idx, results):
                hyp = res.hypotheses[0]
                if hyp and hyp[0] == prefix:
                    hyp = hyp[1:]
                ids = self.tokenizer.convert_tokens_to_ids(hyp)
                out[i] = self.tokenizer.decode(ids, skip_special_tokens=True).strip()
        return out

    def describe(self) -> dict:
        return {"backend": self.name, "hf_name": self.hf_name, "model_dir": str(self.model_dir.name),
                "compute_type": self.cfg["decoding"].get("compute_type", "int8")}


class HFTranslator(_SeqToSeqBase):
    """Plain transformers + PyTorch; use on a GPU (Colab) or for debugging."""

    name = "transformers"

    def __init__(self, cfg: dict, system: str):
        super().__init__(cfg, system)
        import torch
        from transformers import AutoModelForSeq2SeqLM

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.model = AutoModelForSeq2SeqLM.from_pretrained(self.hf_name, torch_dtype=dtype).to(self.device).eval()
        self.torch = torch

    def translate(self, texts: list[str], src: str, tgt: str) -> list[str]:
        self._set_src(src)
        forced = self.tokenizer.convert_tokens_to_ids(self._target_token(tgt))
        out = [""] * len(texts)
        order = [i for i in self._order(texts) if texts[i].strip()]
        bs = int(self.decoding["batch_size"])
        for start in range(0, len(order), bs):
            idx = order[start:start + bs]
            enc = self.tokenizer([texts[i] for i in idx], return_tensors="pt", padding=True,
                                 truncation=True, max_length=400).to(self.device)
            with self.torch.no_grad():
                gen = self.model.generate(**enc, forced_bos_token_id=forced,
                                          num_beams=int(self.decoding["beam_size"]),
                                          max_new_tokens=int(self.decoding["max_decoding_length"]))
            dec = self.tokenizer.batch_decode(gen, skip_special_tokens=True)
            for i, text in zip(idx, dec):
                out[i] = text.strip()
        return out

    def describe(self) -> dict:
        return {"backend": self.name, "hf_name": self.hf_name, "device": self.device}


class ClaudeTranslator(Translator):
    """LLM translation through the Anthropic API (optional third system)."""

    name = "anthropic"

    def __init__(self, cfg: dict, system: str):
        import anthropic

        self.cfg = cfg
        spec = cfg["systems"][system]
        self.model = spec["model"]
        self.batch_size = int(spec.get("batch_size", 16))
        self.client = anthropic.Anthropic(max_retries=8)

    def _variety(self, code: str) -> str:
        return self.cfg["languages"][code]["variety"]

    def request(self, prompt: str, schema: dict) -> dict:
        return dict(model=self.model, max_tokens=8192, messages=[{"role": "user", "content": prompt}],
                    output_config={"format": {"type": "json_schema", "schema": schema}})

    def _call(self, segments: list[str], src: str, tgt: str) -> list[str]:
        schema = {
            "type": "object",
            "properties": {"translations": {"type": "array", "items": {"type": "string"}}},
            "required": ["translations"],
            "additionalProperties": False,
        }
        numbered = [{"id": i + 1, "text": s} for i, s in enumerate(segments)]
        prompt = (
            f"Translate each segment from {self._variety(src)} into {self._variety(tgt)}.\n"
            "Rules: translate every segment independently and completely; keep personal names as names "
            "(transliterate, never translate their meaning); keep numbers, dates and amounts exact; "
            "write only the translation of each segment.\n"
            f"Return exactly {len(segments)} translations in the same order.\n\n"
            + json.dumps(numbered, ensure_ascii=False)
        )
        resp = self.client.messages.create(**self.request(prompt, schema))
        text = next(b.text for b in resp.content if b.type == "text")
        return json.loads(text)["translations"]

    def translate(self, texts: list[str], src: str, tgt: str) -> list[str]:
        out: list[str] = []
        for start in range(0, len(texts), self.batch_size):
            chunk = texts[start:start + self.batch_size]
            got = self._call(chunk, src, tgt)
            if len(got) != len(chunk):            # alignment broke: fall back to one call per segment
                got = [self._call([s], src, tgt)[0] for s in chunk]
            out.extend(g.strip() for g in got)
        return out

    def describe(self) -> dict:
        return {"backend": self.name, "model": self.model}


def ensure_ct2_model(hf_name: str, out_dir: Path, quantization: str = "int8") -> None:
    if (out_dir / "model.bin").exists():
        return
    from ctranslate2.converters import TransformersConverter

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    TransformersConverter(hf_name).convert(str(out_dir), quantization=quantization, force=True)


def make_translator(cfg: dict, system: str, backend: str = "auto") -> Translator:
    family = cfg["systems"][system]["family"]
    if family == "anthropic":
        return ClaudeTranslator(cfg, system)
    if backend == "auto":
        try:
            import torch  # noqa: F401
            backend = "hf" if torch.cuda.is_available() else "ct2"
        except ImportError:
            backend = "ct2"
    return HFTranslator(cfg, system) if backend == "hf" else CT2Translator(cfg, system)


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
        log(f"  {route}: {n} segments in {timings[route]:.1f}s ({n / max(timings[route], 1e-9):.2f} seg/s)")
        return hyps

    if "direct" in routes:
        step("direct", ts.src, d.src, d.tgt)
    if "pivot" in routes:
        english = step("pivot_en", ts.src, d.src, pivot)
        step("pivot", english, pivot, d.tgt)
    if "oracle" in routes and ts.eng and any(e.strip() for e in ts.eng):
        step("oracle", ts.eng, pivot, d.tgt)

    meta = {"system": system, "testset": ts.name, "direction": d.key, "segments": n, "part": part,
            "routes": routes, "seconds": timings, "decoding": cfg["decoding"], **translator.describe()}
    write_json(out("meta").with_suffix(".json"), meta)
    return meta
