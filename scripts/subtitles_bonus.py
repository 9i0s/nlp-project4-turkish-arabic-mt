"""Bonus "Subtitle translation": translate subtitles without spoiling the dramatic reveal.

    python scripts/subtitles_bonus.py            # needs the NLLB model (transformers) and ANTHROPIC_API_KEY

Turkish is verb-final, so a Turkish line often keeps its reveal ("...dün gece ölmüş", "...died last
night") for the last cue, while Arabic prefers verb-first order and would put "died" in the first cue.
data/subtitles/tr-ar.jsonl holds 22 original scenes (2-3 cues each) with the reveal in the last cue,
the Arabic forms that count as the reveal, and an Arabic reference that keeps it last.

Strategies, all with the announced NLLB recipe (4 beams, forced target tag) unless marked LLM:
  cue_by_cue     each cue translated on its own (line by line)
  sentence       the scene translated as one sentence, then cut into cues by length
  reveal_aware   the scene translated as one sentence with the 4 beam candidates returned; we keep the
                 candidate whose reveal comes latest and start the last cue right before the reveal
  llm_plain      Claude Haiku 5.5, "translate these cues, keep the number of cues"
  llm_reveal     the same plus: keep the reveal in the last cue (a nominal sentence if needed)
A scene is spoiled when a reveal form appears before the last cue; the reveal is lost when it appears
nowhere. chrF++ compares the joined cues with the joined reference.
Writes results/bonus/subtitles.json and results/SUBTITLES.md.
"""
import json
import os

import _bootstrap  # noqa: F401
from sacrebleu.metrics import CHRF

from mt4.analysis import contains
from mt4.config import ROOT, load_config, results_dir
from mt4.io_utils import append_jsonl, read_jsonl, write_json
from mt4.translate import utc_now

DATA = ROOT / "data" / "subtitles" / "tr-ar.jsonl"
OUT = results_dir() / "bonus"
CACHE = OUT / "subtitles_cache.jsonl"     # Claude's cues per (strategy, scene): a rerun reuses them
SRC, TGT = "tur_Latn", "arb_Arab"


def split_by_length(text: str, k: int) -> list[str]:
    words = text.split()
    if k <= 1 or len(words) < k:
        return [text] + [""] * (k - 1)
    total = sum(len(w) + 1 for w in words)
    cues, cur, acc, target = [], [], 0, total / k
    for w in words:
        cur.append(w)
        acc += len(w) + 1
        if len(cues) < k - 1 and acc >= target * (len(cues) + 1):
            cues.append(" ".join(cur))
            cur = []
    cues.append(" ".join(cur))
    while len(cues) < k:
        cues.append("")
    return cues


def reveal_pos(text: str, forms: list[str]) -> int | None:
    """Index of the first word that matches a reveal form, or None."""
    words = text.split()
    for i, w in enumerate(words):
        if any(contains(w, f, TGT) for f in forms if " " not in f):
            return i
    for f in forms:                                   # multi-word forms: find the first word of the phrase
        if " " in f and contains(text, f, TGT):
            first = f.split()[0]
            for i, w in enumerate(words):
                if contains(w, first, TGT):
                    return i
    return None


def cut_before_reveal(text: str, forms: list[str], k: int) -> list[str]:
    words = text.split()
    pos = reveal_pos(text, forms)
    if pos is None or pos == 0:
        return split_by_length(text, k)
    head, last = " ".join(words[:pos]), " ".join(words[pos:])
    return split_by_length(head, k - 1) + [last]


def score(scene, cues):
    forms = scene["reveal_ar"]
    early = " ".join(cues[:-1])
    spoiled = any(contains(early, f, TGT) for f in forms)
    in_last = any(contains(cues[-1], f, TGT) for f in forms)
    return {"spoiled": spoiled, "kept_last": in_last and not spoiled, "lost": not spoiled and not in_last,
            "max_cue_chars": max(len(c) for c in cues)}


def claude_cues(client_cls, scene, reveal_rule: bool, model: str):
    n = len(scene["cues"])
    rule = ("\nThe last cue holds a dramatic reveal. Keep the reveal in the last cue: do not mention it in an "
            "earlier cue. Arabic prefers verb-first order, so use a nominal sentence (subject first) or leave the "
            "sentence open with '...' if that keeps the reveal last.") if reveal_rule else ""
    prompt = (f"Translate these {n} Turkish subtitle cues of one scene into Modern Standard Arabic. Return exactly "
              f"{n} cues in order, one per subtitle line, as they would appear on screen.{rule}\n\n"
              + json.dumps(scene["cues"], ensure_ascii=False))
    schema = {"type": "object", "properties": {"cues": {"type": "array", "items": {"type": "string"}}},
              "required": ["cues"], "additionalProperties": False}
    out = client_cls.complete_json(prompt, schema, max_tokens=1024)["cues"]
    out = [c.strip() for c in out][:n]
    return out + [""] * (n - len(out))


def main():
    cfg = load_config()
    scenes = read_jsonl(DATA)
    from mt4.translate import ClaudeTranslator, make_translator

    nllb = make_translator(cfg, "nllb600m")
    started = utc_now()
    results = {s["id"]: {"scene": s, "outputs": {}} for s in scenes}

    flat = [c for s in scenes for c in s["cues"]]
    flat_out = nllb.translate(flat, SRC, TGT)
    k = 0
    for s in scenes:
        n = len(s["cues"])
        results[s["id"]]["outputs"]["cue_by_cue"] = flat_out[k:k + n]
        k += n
    joined = [" ".join(c.strip(". ") for c in s["cues"]) for s in scenes]
    best = nllb.translate(joined, SRC, TGT)
    nbest = nllb.translate(joined, SRC, TGT, n_best=4)
    for s, one, cands in zip(scenes, best, nbest):
        n = len(s["cues"])
        results[s["id"]]["outputs"]["sentence"] = split_by_length(one, n)
        ranked = []
        for rank, c in enumerate(cands):
            pos = reveal_pos(c, s["reveal_ar"])
            frac = (pos / max(len(c.split()), 1)) if pos is not None else -1
            ranked.append((frac, -rank, c))
        choice = max(ranked)[2]
        results[s["id"]]["outputs"]["reveal_aware"] = cut_before_reveal(choice, s["reveal_ar"], n)
        results[s["id"]]["nbest"] = cands

    cache = {(r["strategy"], r["id"]): r["cues"] for r in read_jsonl(CACHE)} if CACHE.exists() else {}
    calls = {"new": 0, "cached": 0}
    have_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    llm = ClaudeTranslator(cfg["judge"]["model"]) if have_key else None
    for s in scenes:
        for strategy, rule in (("llm_plain", False), ("llm_reveal", True)):
            if (strategy, s["id"]) in cache:
                calls["cached"] += 1
            elif have_key:
                calls["new"] += 1
                cache[(strategy, s["id"])] = claude_cues(llm, s, rule, cfg["judge"]["model"])
                append_jsonl(CACHE, {"strategy": strategy, "id": s["id"], "cues": cache[(strategy, s["id"])]})
            if (strategy, s["id"]) in cache:
                results[s["id"]]["outputs"][strategy] = cache[(strategy, s["id"])]

    chrf = CHRF(word_order=2)
    strategies = ["cue_by_cue", "sentence", "reveal_aware", "llm_plain", "llm_reveal"]
    summary = {}
    for st in strategies:
        rows = [(r["scene"], r["outputs"][st]) for r in results.values() if st in r["outputs"]]
        if not rows:
            continue
        scores = [score(s, c) for s, c in rows]
        hyps = [" ".join(c) for _, c in rows]
        refs = [" ".join(s["ref"]) for s, _ in rows]
        summary[st] = {"n": len(rows), "spoiled": sum(x["spoiled"] for x in scores),
                       "kept_last": sum(x["kept_last"] for x in scores), "lost": sum(x["lost"] for x in scores),
                       "chrf": round(chrf.corpus_score(hyps, [refs]).score, 1),
                       "cues_over_42_chars": sum(x["max_cue_chars"] > 42 for x in scores)}
        for (s, c), x in zip(rows, scores):
            results[s["id"]].setdefault("scores", {})[st] = x
    OUT.mkdir(parents=True, exist_ok=True)
    run = {"started_utc": started, "finished_utc": utc_now(), "seed": cfg["project"]["seed"],
           "git_commit": os.environ.get("GITHUB_SHA"), "github_run": os.environ.get("GITHUB_RUN_ID"),
           "scenes": len(scenes), "reveal_aware_beams": 4,
           "llm": {"model": cfg["judge"]["model"], "claude_calls_new": calls["new"], "claude_calls_cached": calls["cached"]},
           "nllb": nllb.describe()}
    write_json(OUT / "subtitles.json", {"summary": summary, "scenes": results, "run": run})

    labels = {"cue_by_cue": "NLLB, line by line", "sentence": "NLLB, whole sentence cut by length",
              "reveal_aware": "NLLB, reveal-aware (latest reveal among 4 beams, cut before it)",
              "llm_plain": "Claude Haiku 5.5, plain", "llm_reveal": "Claude Haiku 5.5, told to keep the reveal last"}
    md = ["# Subtitles without spoiling the reveal (bonus)", "",
          f"{len(scenes)} original Turkish scenes, reveal in the last cue; Arabic references keep it last "
          "(drafted by Claude; for bilingual review). Spoiled = a reveal form appears before the last cue. "
          "Because the references were drafted with Claude, chrF++ favours the two Claude strategies; compare "
          "the NLLB strategies with each other, and all strategies on the spoiler counts.", "",
          "| Strategy | Scenes | Spoiled | Reveal kept for the last cue | Reveal lost | chrF++ | Scenes with a cue > 42 chars |",
          "|---|---|---|---|---|---|---|"]
    for st, v in summary.items():
        md.append(f"| {labels[st]} | {v['n']} | {v['spoiled']} | {v['kept_last']} | {v['lost']} | {v['chrf']} | {v['cues_over_42_chars']} |")
    md += ["", "## Scenes", ""]
    for r in results.values():
        s = r["scene"]
        md += [f"### {s['id']}: {s['risk']}", "", "| | Cues |", "|---|---|",
               "| Turkish | " + " / ".join(s["cues"]) + " |", "| Reference | " + " / ".join(s["ref"]) + " |"]
        for st in strategies:
            if st in r["outputs"]:
                flag = r.get("scores", {}).get(st, {})
                mark = "spoiled" if flag.get("spoiled") else ("kept" if flag.get("kept_last") else "lost")
                md.append(f"| {labels[st]} ({mark}) | " + " / ".join(r["outputs"][st]) + " |")
        md.append("")
    (results_dir() / "SUBTITLES.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
