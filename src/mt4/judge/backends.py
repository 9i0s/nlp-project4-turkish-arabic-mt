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
    def judge(self, system: str, user: str, with_reference: bool) -> dict:
        ...


def _retry(fn, attempts: int = 6):
    for k in range(attempts):
        try:
            return fn()
        except Exception as exc:  # network hiccups, 429, 5xx
            if k == attempts - 1:
                raise
            wait = min(60, 2 ** k + random.random())
            print(f"    retry {k + 1}/{attempts - 1} after {type(exc).__name__}: {str(exc)[:120]} (sleep {wait:.0f}s)")
            time.sleep(wait)


class AnthropicJudge(JudgeBackend):
    def __init__(self, model: str, temperature: float = 0.0, max_tokens: int = 1500):
        import anthropic

        self.anthropic = anthropic
        self.name = model
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.client = anthropic.Anthropic(max_retries=8)
        self._use_temperature = True

    def judge(self, system: str, user: str, with_reference: bool) -> dict:
        kwargs = dict(model=self.model, max_tokens=self.max_tokens, system=system,
                      messages=[{"role": "user", "content": user}],
                      output_config={"format": {"type": "json_schema", "schema": prompts.schema(with_reference)}})
        if self._use_temperature:
            kwargs["temperature"] = self.temperature
        try:
            resp = self.client.messages.create(**kwargs)
        except self.anthropic.BadRequestError as exc:
            if "temperature" in str(exc) and self._use_temperature:
                self._use_temperature = False      # some models fix their own sampling settings
                return self.judge(system, user, with_reference)
            raise
        if resp.stop_reason == "refusal":
            return {"verdict": "review", "rationale": "model refused", "needs_more_context": False,
                    "confidence": "low", "_usage": _usage(resp)}
        text = next(b.text for b in resp.content if b.type == "text")
        data = json.loads(text)
        data["verdict"] = _canonical(data.get("verdict"))
        data["_usage"] = _usage(resp)
        return data


def _usage(resp) -> dict:
    u = getattr(resp, "usage", None)
    return {"input_tokens": getattr(u, "input_tokens", 0), "output_tokens": getattr(u, "output_tokens", 0)}


def _canonical(v) -> str:
    v = str(v or "").strip()
    for label in prompts.VERDICTS:          # enum casing may differ (structured-outputs docs)
        if v.lower() == label.lower():
            return label
    return "review"


class OpenAICompatibleJudge(JudgeBackend):
    """Any /chat/completions endpoint with JSON-schema output: OpenAI, OpenRouter (Kimi), Gemini's
    OpenAI-compatible endpoint."""

    def __init__(self, model: str, base_url: str = "https://api.openai.com/v1", key_env: str = "OPENAI_API_KEY",
                 temperature: float = 0.0):
        self.name = model
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.key = os.environ[key_env]
        self.temperature = temperature

    def judge(self, system: str, user: str, with_reference: bool) -> dict:
        body = {
            "model": self.model, "temperature": self.temperature,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "verdict", "strict": True, "schema": prompts.schema(with_reference)}},
        }

        def call():
            r = requests.post(f"{self.base_url}/chat/completions", json=body, timeout=120,
                              headers={"Authorization": f"Bearer {self.key}"})
            r.raise_for_status()
            return r.json()

        out = _retry(call)
        data = json.loads(out["choices"][0]["message"]["content"])
        data["verdict"] = _canonical(data.get("verdict"))
        usage = out.get("usage", {})
        data["_usage"] = {"input_tokens": usage.get("prompt_tokens", 0), "output_tokens": usage.get("completion_tokens", 0)}
        return data


class JEVJudge:
    """TypeSafe AI's JEV ("System One" decision model). It returns probabilities over typed labels
    instead of text, so low confidence can be routed to a human or a stronger judge.
    API: POST https://api.typesafe.ai/v1/systemone  {model, state, questions:{key:{type:'choice',
    instructions, criteria:{label: description}}}} -> answers[key] = {choice, probabilities, confidence}.
    """

    name = "jev"

    def __init__(self):
        self.url = os.environ.get("TYPESAFE_JEV_URL", "https://api.typesafe.ai/v1/systemone")
        self.model = os.environ.get("TYPESAFE_JEV_MODEL", "jev-1.13.0")
        self.key = os.environ["TYPESAFE_API_KEY"]

    def choice(self, state: str, instructions: str, criteria: dict[str, str]) -> dict:
        body = {"model": self.model, "state": state,
                "questions": {"verdict": {"type": "choice", "instructions": instructions, "criteria": criteria}}}

        def call():
            r = requests.post(self.url, json=body, timeout=60, headers={"Authorization": f"Bearer {self.key}"})
            r.raise_for_status()
            return r.json()

        ans = _retry(call)["answers"]["verdict"]
        return {"choice": ans.get("choice"), "confidence": float(ans.get("confidence", 0.0)),
                "probabilities": {k: float(v) for k, v in ans.get("probabilities", {}).items()}}


class MockJudge(JudgeBackend):
    """Deterministic offline judge for tests and dry runs: prefers the candidate with the higher
    character overlap with the reference (or the longer non-empty one in blind passes)."""

    name = "mock"

    def judge(self, system: str, user: str, with_reference: bool) -> dict:
        def grab(tag):
            start = user.find(f"<{tag}>")
            end = user.find(f"</{tag}>")
            return user[start + len(tag) + 2:end].strip() if start >= 0 and end > start else ""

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
    """'claude-haiku-5-5' | 'openai:gpt-...' | 'openrouter:moonshotai/kimi-...' | 'mock'."""
    if spec == "mock":
        return MockJudge()
    if spec.startswith("openai:"):
        return OpenAICompatibleJudge(spec.split(":", 1)[1], temperature=temperature)
    if spec.startswith("openrouter:"):
        return OpenAICompatibleJudge(spec.split(":", 1)[1], "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY",
                                     temperature)
    if spec.startswith("gemini:"):
        return OpenAICompatibleJudge(spec.split(":", 1)[1], "https://generativelanguage.googleapis.com/v1beta/openai",
                                     "GEMINI_API_KEY", temperature)
    return AnthropicJudge(spec, temperature=temperature)
