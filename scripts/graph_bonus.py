"""Bonus "Facts as a graph": turn a factual sentence into a small graph of entities, relationships and
properties before translating it, and translate with the graph.

    python scripts/graph_bonus.py          # needs ANTHROPIC_API_KEY and the NLLB model (transformers)

Step 1, before any translation: Claude Haiku 5.5 reads the SOURCE and returns a graph
    entities   [{id, text, type, is_personal_name, target_form}]   (names: spelling in the target script)
    relations  [{subject, predicate, object}]                       (who does what to whom)
    properties [{entity, attribute, value}]                         (numbers, dates, places, negation)
Step 2, translation with the graph:
    graph_nllb  the announced NLLB recipe (direct, 4 beams), but every personal name in the graph is
                replaced by a placeholder before translation and put back in the graph's target spelling
                (protects names that are ordinary words: Barış "peace", Doğan "falcon", Umut "hope")
    llm_graph   Claude translates with the graph and must keep every fact in it
    llm_plain   Claude translates without the graph (ablation: what the graph adds)
Step 3, evaluation on the frozen items: challenge-set fact checks (both directions), names and numbers
kept on the first 60 frozen NTREX judge items per direction, chrF++/BLEU on those items.
Writes results/bonus/graph.json, results/GRAPH.md and, for the challenge sets, full output files under
results/translations/<graph_nllb|llm_graph|llm_plain>/challenge/ so the judge can compare them.
"""
import json
import os
import re
import sys

import _bootstrap  # noqa: F401
from sacrebleu.metrics import BLEU, CHRF

from mt4.analysis import check_item, contains, numbers_preserved
from mt4.config import Direction, load_config, results_dir, translation_path
from mt4.data import load_testset, manifest_digest, verify_frozen
from mt4.io_utils import append_jsonl, read_json, read_jsonl, write_json, write_lines
from mt4.translate import utc_now

OUT = results_dir() / "bonus"
GRAPH_SCHEMA = {
    "type": "object",
    "properties": {
        "entities": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"}, "text": {"type": "string"},
            "type": {"type": "string", "enum": ["person", "organization", "place", "object", "time", "number", "other"]},
            "is_personal_name": {"type": "boolean"}, "target_form": {"type": "string"}},
            "required": ["id", "text", "type", "is_personal_name", "target_form"], "additionalProperties": False}},
        "relations": {"type": "array", "items": {"type": "object", "properties": {
            "subject": {"type": "string"}, "predicate": {"type": "string"}, "object": {"type": "string"}},
            "required": ["subject", "predicate", "object"], "additionalProperties": False}},
        "properties": {"type": "array", "items": {"type": "object", "properties": {
            "entity": {"type": "string"}, "attribute": {"type": "string"}, "value": {"type": "string"}},
            "required": ["entity", "attribute", "value"], "additionalProperties": False}},
    },
    "required": ["entities", "relations", "properties"], "additionalProperties": False,
}
TRANSLATION_SCHEMA = {"type": "object", "properties": {"translation": {"type": "string"}},
                      "required": ["translation"], "additionalProperties": False}
PROCLITIC_AR = "وفبلك"


def extract_graph(llm, text, src_name, tgt_name):
    prompt = (f"Turn this {src_name} sentence into a small graph of facts before it is translated into {tgt_name}.\n"
              "entities: every participant, object, place, time and number, with the exact text as it appears in the "
              "sentence (without case suffixes), its type, whether it is a personal name, and target_form: how it must "
              f"appear in {tgt_name} (personal names transliterated in {tgt_name} script, never translated by meaning; "
              "numbers as digits; other entities translated).\n"
              "relations: who does what to whom, as (subject id, short English predicate, object id).\n"
              "properties: numbers, dates, durations, places, negation and modality attached to an entity.\n"
              "Keep it small: only facts stated in the sentence.\n\nSentence: " + text)
    return llm.complete_json(prompt, GRAPH_SCHEMA, max_tokens=2048)


def protect_names(text, graph, src_lang):
    """Replace personal names by placeholders X1, X2... Returns (text, {placeholder: target_form})."""
    slots = {}
    names = sorted((e for e in graph["entities"] if e["is_personal_name"] and e["text"].strip()),
                   key=lambda e: -len(e["text"]))
    for k, e in enumerate(names, 1):
        ph = f"X{k}"
        name = e["text"].strip()
        if src_lang.startswith("arb"):
            # Arabic proclitics attach to the name (ونور = and Nour): keep them, separated by a space
            pattern = re.compile(rf"(^|\s)([{PROCLITIC_AR}]?){re.escape(name)}(?=\s|$|[.,،؛!?])")
            new = pattern.sub(lambda m: f"{m.group(1)}{m.group(2) + ' ' if m.group(2) else ''}{ph}", text)
        else:
            new = text.replace(name, ph)
        if new != text:
            slots[ph] = e["target_form"].strip()
            text = new
    return text, slots


def restore_names(text, slots):
    lost = []
    for ph, form in slots.items():
        n = ph[1:]
        variants = [ph, f"X {n}", f"إكس {n}", f"اكس {n}", f"X{chr(0x660 + int(n))}" if n.isdigit() and len(n) == 1 else ph]
        hit = next((v for v in variants if v in text), None)
        if hit:
            text = text.replace(hit, form)
        else:
            lost.append(ph)
    return text, lost


def llm_translate(llm, text, src_name, tgt_name, graph=None):
    if graph is None:
        prompt = f"Translate this {src_name} text into {tgt_name}. Output only the translation.\n\n{text}"
    else:
        prompt = (f"Translate this {src_name} text into {tgt_name}. Before translating, the facts in it were turned "
                  "into a graph (JSON below). Your translation must keep every fact in the graph: who does what to "
                  "whom, numbers, dates, negation and modality; render each personal name with its target_form, as "
                  "a name, never by its meaning.\n\nGraph: " + json.dumps(graph, ensure_ascii=False) + f"\n\nText: {text}")
    return llm.complete_json(prompt, TRANSLATION_SCHEMA, max_tokens=2048)["translation"].strip()


def names_kept(graph, hyp, tgt):
    forms = [e["target_form"] for e in graph["entities"] if e["is_personal_name"] and e["target_form"].strip()]
    if not forms:
        return None
    return sum(all(contains(hyp, w, tgt) for w in f.split()) for f in forms) / len(forms)



LABELS = {"baseline_direct": "NLLB direct (baseline)", "baseline_pivot": "NLLB pivot (baseline)",
          "graph_nllb": "NLLB direct + graph (names protected)", "llm_plain": "Claude, no graph",
          "llm_graph": "Claude + graph"}


def write_md(cfg, report, examples):
    """GRAPH.md from the numbers in graph.json (also run alone with --md-only, no API calls)."""
    pctf = lambda x: "–" if x is None else f"{x:.0%}"  # noqa: E731
    md = ["# Facts as a graph before translation (bonus)", "",
          "Before translating, Claude Haiku 5.5 turns each source sentence into a small graph: entities (with a "
          "target-script spelling for personal names), relations (who does what to whom) and properties (numbers, "
          "dates, negation). The graph then guides two translators: NLLB (names swapped for placeholders, then put "
          "back as names) and Claude (told to keep every fact in the graph).", "",
          "How to read the columns:", "",
          "* **Challenge checks** and **name probes** are the independent test: each frozen challenge item names the "
          "fact to keep, and the check does not use the graph.",
          "* **Graph spelling kept** counts how often the graph's own target-script spelling of a name appears in the "
          "output. It favours the graph routes by construction (they are told to use that spelling), so read it as a "
          "check that name protection worked, not as a fair comparison.",
          "* **Numbers kept** counts the digit-written numbers of the source that reappear in the output (the "
          "same rule as the main analysis).",
          "* chrF++ and BLEU use 60 NTREX sentences with professional references. The challenge-set references were "
          "drafted with Claude's help, so reference-based scores on the challenge set (in REPORT.md) favour Claude "
          "outputs; we do not use them here.", ""]
    for dkey, e in report["directions"].items():
        s, t = dkey.split("-")
        md += [f"## {cfg['languages'][s]['name']} → {cfg['languages'][t]['name']}", "",
               "| Route | Challenge checks passed | Name probes passed | Graph spelling kept (challenge) | "
               "Graph spelling kept (NTREX 60) | Numbers kept (NTREX 60) | chrF++ (NTREX 60) | BLEU (NTREX 60) |",
               "|---|---|---|---|---|---|---|---|"]
        for name, label in LABELS.items():
            c, n = e.get("challenge", {}).get(name), e.get("ntrex", {}).get(name)
            if not c and not n:
                continue
            probes = (c or {}).get("by_category", {}).get("name_as_word")
            md.append(f"| {label} | {c['checks_passed']}/{c['checks']} | "
                      f"{f'{probes[0]}/{probes[1]}' if probes else '–'} | {pctf(c.get('names_kept'))} | "
                      f"{pctf(n.get('names_kept')) if n else '–'} | "
                      f"{pctf(n.get('numbers_kept')) if n and 'numbers_in_source' in n else '–'} | "
                      f"{n.get('chrf', '–') if n else '–'} | {n.get('bleu', '–') if n else '–'} |")
        ch = e.get("challenge", {})
        if "placeholders_lost" in ch:
            md += ["", f"Name protection: {ch.get('names_protected', 0)} names swapped for placeholders, "
                       f"{ch['placeholders_lost']} placeholder(s) lost by NLLB on the challenge set."]
        md.append("")
    md += ["## Examples", ""]
    for ex in examples:
        md += [f"### {ex['id']} ({ex['direction']})", "", f"Source: {ex['src']}", "",
               "Graph: `" + json.dumps({k: ex['graph'][k] for k in ('entities', 'relations')}, ensure_ascii=False) + "`", "",
               "| Route | Output |", "|---|---|"]
        for name, label in LABELS.items():
            if name in ex:
                md.append(f"| {label} | {ex[name]} |")
        md.append("")
    (results_dir() / "GRAPH.md").write_text("\n".join(md) + "\n", encoding="utf-8")

def main():
    cfg = load_config()
    if "--md-only" in sys.argv:
        g = read_json(OUT / "graph.json")
        write_md(cfg, {"directions": g["directions"]}, g.get("examples", []))
        return
    manifest = verify_frozen(cfg)
    from mt4.translate import ClaudeTranslator, make_translator

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set")
    llm = ClaudeTranslator(cfg["judge"]["model"])
    nllb = make_translator(cfg, "nllb600m")
    OUT.mkdir(parents=True, exist_ok=True)
    cache_path = OUT / "graph_cache.jsonl"
    cache = {(r["kind"], r["key"]): r["value"] for r in read_jsonl(cache_path)} if cache_path.exists() else {}

    calls = {"new": 0, "cached": 0}

    def cached(kind, key, fn):
        if (kind, key) not in cache:
            cache[(kind, key)] = fn()
            calls["new"] += 1
            append_jsonl(cache_path, {"kind": kind, "key": key, "value": cache[(kind, key)]})
        else:
            calls["cached"] += 1
        return cache[(kind, key)]

    chrf, bleu = CHRF(word_order=2), BLEU()
    report = {"directions": {}}
    started = utc_now()
    examples = []
    for d in cfg["directions"]:
        direction = Direction(d["src"], d["tgt"])
        src_name, tgt_name = cfg["languages"][direction.src]["variety"], cfg["languages"][direction.tgt]["variety"]
        entry = {}
        for testset in ("challenge", "ntrex"):
            ts = load_testset(cfg, testset, direction)
            if testset == "ntrex":
                keep = manifest["subsets"][direction.key]["judge_ids"][:60]
                idx = [ts.ids.index(i) for i in keep]
            else:
                idx = list(range(len(ts)))
            srcs = [ts.src[i] for i in idx]
            graphs = [cached("graph", f"{direction.key}|{ts.ids[i]}", lambda s=s: extract_graph(llm, s, src_name, tgt_name))
                      for i, s in zip(idx, srcs)]
            protected = [protect_names(s, g, direction.src) for s, g in zip(srcs, graphs)]
            raw = nllb.translate([p for p, _ in protected], direction.src, direction.tgt)
            restored = [restore_names(h, slots) for h, (_, slots) in zip(raw, protected)]
            outs = {
                "graph_nllb": [h for h, _ in restored],
                "llm_plain": [cached("llm_plain", f"{direction.key}|{ts.ids[i]}", lambda s=s: llm_translate(llm, s, src_name, tgt_name))
                              for i, s in zip(idx, srcs)],
                "llm_graph": [cached("llm_graph", f"{direction.key}|{ts.ids[i]}",
                                     lambda s=s, g=g: llm_translate(llm, s, src_name, tgt_name, g))
                              for i, s, g in zip(idx, srcs, graphs)],
            }
            base = {}
            for route in ("direct", "pivot"):
                p = translation_path("nllb600m", testset, direction, route)
                if p.exists():
                    lines = p.read_text(encoding="utf-8").splitlines()
                    base[f"baseline_{route}"] = [lines[i] for i in idx]
            allout = base | outs
            res = {"n": len(idx), "placeholders_lost": sum(len(lost) for _, lost in restored),
                   "names_protected": sum(len(slots) for _, slots in protected)}
            for name, hyps in allout.items():
                r = {}
                if testset == "challenge":
                    items = [check_item(ts.meta[i], h, direction.tgt) for i, h in zip(idx, hyps)]
                    checked = [it for it in items if it["checked"]]
                    r["checks_passed"] = sum(it["passed"] for it in checked)
                    r["checks"] = len(checked)
                    cats = {}
                    for it in checked:
                        c = cats.setdefault(it["category"], [0, 0])
                        c[0] += it["passed"]
                        c[1] += 1
                    r["by_category"] = cats
                else:
                    refs = [ts.ref[i] for i in idx]
                    r["chrf"] = round(chrf.corpus_score(hyps, [refs]).score, 1)
                    r["bleu"] = round(bleu.corpus_score(hyps, [refs]).score, 1)
                nk = [names_kept(g, h, direction.tgt) for g, h in zip(graphs, hyps)]
                nk = [x for x in nk if x is not None]
                r["names_kept"] = (sum(nk) / len(nk)) if nk else None
                # digit-written source numbers that reappear (as in the main analysis); number words such
                # as Turkish "bir" (also "a") are not counted
                found = [numbers_preserved(s, h) for s, h in zip(srcs, hyps)]
                tot = sum(e for _, e in found)
                r["numbers_kept"] = (sum(f for f, _ in found) / tot) if tot else None
                r["numbers_in_source"] = tot
                res[name] = r
            res["ids"] = [ts.ids[i] for i in idx]
            res["outputs"] = allout                     # every route's output, so the table can be checked
            entry[testset] = res
            if testset == "challenge":
                for name, hyps in outs.items():
                    full = [""] * len(ts)
                    for i, h in zip(idx, hyps):
                        full[i] = h
                    write_lines(translation_path(name, "challenge", direction, "direct"), full)
                for k2, i in enumerate(idx):
                    if ts.meta[i]["category"] in ("name_as_word", "role") and len(examples) < 8:
                        examples.append({"direction": direction.key, "id": ts.ids[i], "src": srcs[k2], "graph": graphs[k2],
                                         **{n: allout[n][k2] for n in allout}})
        report["directions"][direction.key] = entry
        print(direction.key, json.dumps({t: {k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != 'by_category'})
                                             for k, v in e.items()} for t, e in entry.items()}, ensure_ascii=False)[:1500])
    report["run"] = {
        "started_utc": started, "finished_utc": utc_now(), "seed": cfg["project"]["seed"],
        "git_commit": os.environ.get("GITHUB_SHA"), "github_run": os.environ.get("GITHUB_RUN_ID"),
        "frozen_manifest_sha256": manifest_digest(cfg),
        "graph_extractor_and_llm_translator": {"model": cfg["judge"]["model"], "temperature": "API default",
                                               "claude_calls_new": calls["new"], "claude_calls_cached": calls["cached"]},
        "nllb": nllb.describe(),
        "items": {dk: {t: e[t]["n"] for t in e} for dk, e in report["directions"].items()},
    }
    write_json(OUT / "graph.json", report | {"examples": examples})

    write_md(cfg, report, examples)


if __name__ == "__main__":
    main()
