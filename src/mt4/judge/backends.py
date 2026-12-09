"""Judge backends. Every backend answers one pass for one item and returns the parsed JSON verdict.

Keys are read from environment variables only (never from files or prompts):
  ANTHROPIC_API_KEY        Claude judges (main judge + council)
  OPENAI_API_KEY           OpenAI-compatible judges (optional council members)
  OPENROUTER_API_KEY       e.g. Kimi through OpenRouter (optional)
  TYPESAFE_API_KEY         JEV (bonus)
"""
from __future__ import annotations

import json
import os
import random
import time
from abc import ABC, abstractmethod

import requests

from . import prompts


class JudgeBackend(ABC):
    name: str

    @abstractmethod
    def judge(self, system: str, user: str, with_reference: bool, compact: bool = False) -> dict:
        ...


def _retry(fn, attempts: int = 6):
    for k in range(attempts):
        try:
            return fn()
        except Exception as exc:  # network hiccups, 429, 5xx
            if k == attempts - 1:
                raise
            wait = min(60, 2 ** k + random.random())
            print(f"    retry {k + 1}/{attempts - 1} after {type(exc).__name__}: {str(exc)[:120]} (sleep {wait:.0f}s)",
                  flush=True)
            time.sleep(wait)


def _failed(reason: str, usage: dict) -> dict:
    """A reply we could not use counts as 'review' (a human must check), never as a crash."""
    return {"verdict": "review", "rationale": f"judge output unusable: {reason}", "needs_more_context": False,
            "reference_conflict": False, "_error": reason, "_usage": usage}


class AnthropicJudge(JudgeBackend):
    """Claude through the Anthropic Messages API with structured JSON output.

    Current SDKs (2.x) expose no sampling parameters on messages.create, so `temperature` is not sent;
    run-to-run variation is what the swap round and the kappa statistics measure."""

    def __init__(self, model: str, temperature: float = 0.0, max_tokens: int = 1200):
        import anthropic

        self.name = model
        self.model = model
        self.max_tokens = max_tokens
        self.client = anthropic.Anthropic(max_retries=8, timeout=120)

    def request(self, system: str, user: str, with_reference: bool, compact: bool = False,
                max_tokens: int | None = None) -> dict:
        sch = prompts.compact_schema(with_reference) if compact else prompts.schema(with_reference)
        return dict(model=self.model, max_tokens=max_tokens or self.max_tokens, system=system,
                    messages=[{"role": "user", "content": user}],
                    output_config={"format": {"type": "json_schema", "schema": sch}})

    def judge(self, system: str, user: str, with_reference: bool, compact: bool = False) -> dict:
        usage = {"input_tokens": 0, "output_tokens": 0}
        max_tokens = self.max_tokens
        reason = "no attempt"
        for attempt in range(3):
            resp = self.client.messages.create(**self.request(system, user, with_reference, compact, max_tokens))
            u = _usage(resp)
            usage = {k: usage[k] + u[k] for k in usage}
            if resp.stop_reason == "refusal":
                return _failed("model refused", usage)
            text = next((b.text for b in resp.content if b.type == "text"), "")
            if resp.stop_reason == "max_tokens":
                reason, max_tokens = f"reply cut at {max_tokens} tokens", max_tokens * 2
                continue
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                reason = f"invalid JSON ({exc.msg})"
                continue
            data["verdict"] = _canonical(data.get("verdict"))
            data["_usage"] = usage
            if attempt:
                data["_retried"] = attempt
            return data
        return _failed(reason, usage)


def _usage(resp) -> dict:
    u = getattr(resp, "usage", None)
    return {"input_tokens": getattr(u, "input_tokens", 0) or 0, "output_tokens": getattr(u, "output_tokens", 0) or 0}


def _canonical(v) -> str:
    v = str(v or "").strip()
    for label in prompts.VERDICTS:          # enum casing may differ (structured-outputs docs)
        if v.lower() == label.lower():
            return label
    return "review"


class OpenAICompatibleJudge(JudgeBackend):
    """Any /chat/completions endpoint with JSON-schema output: a local llama.cpp server (open-weights
    council judges), OpenAI, OpenRouter, Gemini's OpenAI-compatible endpoint."""

    def __init__(self, model: str, base_url: str = "https://api.openai.com/v1", key_env: str | None = "OPENAI_API_KEY",
                 temperature: float = 0.0, name: str | None = None, max_tokens: int = 300):
        self.name = name or model
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.key = os.environ[key_env] if key_env else None
        self.temperature = temperature
        self.max_tokens = max_tokens

    def judge(self, system: str, user: str, with_reference: bool, compact: bool = False) -> dict:
        sch = prompts.compact_schema(with_reference) if compact else prompts.schema(with_reference)
        body = {
            "model": self.model, "temperature": self.temperature, "max_tokens": self.max_tokens if compact else 1500,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "verdict", "strict": True, "schema": sch}},
        }
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}

        def call():
            r = requests.post(f"{self.base_url}/chat/completions", json=body, timeout=600, headers=headers)
            r.raise_for_status()
            return r.json()

        out = _retry(call)
        usage = out.get("usage", {}) or {}
        u = {"input_tokens": usage.get("prompt_tokens", 0), "output_tokens": usage.get("completion_tokens", 0)}
        try:
            data = json.loads(out["choices"][0]["message"]["content"])
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            return _failed(f"invalid JSON ({type(exc).__name__})", u)
        data["verdict"] = _canonical(data.get("verdict"))
        data["_usage"] = u
        return data


class JEVJudge:
    """TypeSafe AI's Jev ("System One" decision model). It returns probabilities over typed labels
    instead of text, so low confidence can be routed to a human.
    API (docs.typesafe.ai, primitives/choice): POST https://api.typesafe.ai/v1/systemone
      {model, state, questions: {<id>: {type: "choice", instructions, criteria: {option: description}}}}
      -> {model, answers: {<id>: {type, choice, confidence, probabilities: {option: p}}}, usage}
    """

    name = "jev"

    def __init__(self):
        self.url = os.environ.get("TYPESAFE_JEV_URL", "https://api.typesafe.ai/v1/systemone")
        self.model = os.environ.get("TYPESAFE_JEV_MODEL", "jev-latest")
        self.key = os.environ["TYPESAFE_API_KEY"]

    def choice(self, state, instructions: str, criteria: dict[str, str]) -> dict:
        body = {"model": self.model, "state": state,
                "questions": {"verdict": {"type": "choice", "instructions": instructions, "criteria": criteria}}}

        def call():
            r = requests.post(self.url, json=body, timeout=60, headers={"Authorization": f"Bearer {self.key}"})
            r.raise_for_status()
            return r.json()

        out = _retry(call)
        ans = out["answers"]["verdict"]
        return {"choice": ans.get("choice"), "confidence": float(ans.get("confidence", 0.0)),
                "probabilities": {k: float(v) for k, v in (ans.get("probabilities") or {}).items()},
                "model": out.get("model"), "usage": out.get("usage", {})}


class JevBackend(JudgeBackend):
    """Jev as a judge next to the LLM judge, in the same three rounds. Jev answers a typed Choice question
    (A, B, tie, review) with probabilities; an answer below the confidence threshold counts as review,
    so a human checks it."""

    name = "jev"

    def __init__(self, threshold: float = 0.9, model: str | None = None):
        if model:
            os.environ.setdefault("TYPESAFE_JEV_MODEL", model)
        self.jev = JEVJudge()
        self.threshold = threshold

    def judge(self, system: str, user: str, with_reference: bool, compact: bool = False) -> dict:
        raise NotImplementedError("Jev takes fields, see judge_pair")

    def judge_pair(self, src_name, tgt_name, source, a, b, reference=None) -> dict:
        instructions, criteria = prompts.jev_question(src_name, tgt_name)
        ans = self.jev.choice(prompts.jev_state(src_name, tgt_name, source, a, b, reference), instructions, criteria)
        verdict = ans["choice"] if ans["choice"] in prompts.VERDICTS else "review"
        low = ans["confidence"] < self.threshold
        return {"verdict": "review" if low else verdict, "jev_choice": ans["choice"], "confidence": ans["confidence"],
                "probabilities": ans["probabilities"], "low_confidence": low, "model": ans.get("model"),
                "needs_more_context": verdict == "review", "reference_conflict": False,
                "rationale": f"Jev chose {ans['choice']} with confidence {ans['confidence']:.2f}",
                "_usage": ans.get("usage") or {}}


class MockJudge(JudgeBackend):
    """Deterministic offline judge for tests and dry runs: prefers the candidate with the higher
    character overlap with the reference (or the longer non-empty one in blind passes)."""

    name = "mock"

    def judge(self, system: str, user: str, with_reference: bool, compact: bool = False) -> dict:
        def grab(tag):
            start = user.find(f"<{tag}>")
            end = user.find(f"</{tag}>")
            return user[start + len(tag) + 2:end].strip() if start >= 0 and end > start else ""

        if compact:
            lines = {ln.split(":", 1)[0].split(" (")[0]: ln.split(":", 1)[1] for ln in user.splitlines() if ":" in ln}
            a, b = lines.get("A", ""), lines.get("B", "")
            ref = lines.get("Reference", lines.get("Source", ""))
        else:
            a, b = grab("candidate_a"), grab("candidate_b")
            ref = grab("reference") if with_reference else grab("source")
        sa, sb = _overlap(a, ref), _overlap(b, ref)
        verdict = "tie" if abs(sa - sb) < 0.02 else ("A" if sa > sb else "B")
        out = {"participants": [], "actions": [], "details": [], "errors_a": [], "errors_b": [],
               "needs_more_context": False, "verdict": verdict, "confidence": "medium",
               "rationale": f"overlap A={sa:.2f} B={sb:.2f}", "_usage": {"input_tokens": 0, "output_tokens": 0}}
        if with_reference:
            out["reference_conflict"] = False
        return out


def _overlap(x: str, y: str) -> float:
    gx = {x[i:i + 3] for i in range(max(len(x) - 2, 0))}
    gy = {y[i:i + 3] for i in range(max(len(y) - 2, 0))}
    return len(gx & gy) / max(len(gx | gy), 1)


def make_backend(spec: str, temperature: float = 0.0) -> JudgeBackend:
    """'claude-haiku-5-5' | 'local:<name>' (llama.cpp server) | 'openai:gpt-...' | 'openrouter:<model>' |
    'gemini:<model>' | 'mock'."""
    if spec == "mock":
        return MockJudge()
    if spec == "jev" or spec.startswith("jev:"):
        return JevBackend(model=spec.split(":", 1)[1] if ":" in spec else None)
    if spec.startswith("local:"):
        name = spec.split(":", 1)[1]
        return OpenAICompatibleJudge(name, os.environ.get("LOCAL_JUDGE_URL", "http://127.0.0.1:8080/v1"), None,
                                     temperature, name=name)
    if spec.startswith("openai:"):
        return OpenAICompatibleJudge(spec.split(":", 1)[1], temperature=temperature)
    if spec.startswith("openrouter:"):
        return OpenAICompatibleJudge(spec.split(":", 1)[1], "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
                                     temperature)
    if spec.startswith("gemini:"):
        return OpenAICompatibleJudge(spec.split(":", 1)[1], "https://generativelanguage.googleapis.com/v1beta/openai",
                                     "GEMINI_API_KEY", temperature)
    return AnthropicJudge(spec, temperature=temperature)
