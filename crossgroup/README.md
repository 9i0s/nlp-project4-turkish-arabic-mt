# Cross-group test kit (bonus: "Write a test that another group can run on its own pair")

A test any group can run on its own language pair with the announced baseline (NLLB-200 distilled 600M,
direct vs English pivot, 4 beams), and that we can run on ours. It checks facts that BLEU does not see.

## What to write (about 2 probes per type, in your source language)

`probe_types.jsonl` lists 8 probe types, each with the failure it targets, an English illustration and
what to write. Every probe is one JSON line:

```json
{"id": "xx-01", "category": "role", "src": "<sentence in your source language>",
 "ref": ["<reference translation in your target language>"],
 "fact": "LOAN: lender = museum, borrower = municipality",
 "context_needed": false,
 "checks": {"must_contain_any": [["<target word>", "<variant>"]], "must_not_contain": ["<wrong word>"], "numbers": [2]}}
```

* `must_contain_any`: a list of groups; each group needs at least one of its words in the output
  (write word stems so inflected forms still match).
* `must_not_contain`: words that signal the failure (e.g. a name translated by its meaning).
* `numbers`: numbers that must survive.
* `context_needed: true` marks probes where the right judge answer is "review".

## Run it

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install "transformers>=4.46,<5" sentencepiece
python crossgroup/run_probes.py --probes their_probes.jsonl --src tur_Latn --tgt arb_Arab
```

It translates every probe directly and through English (the English is printed, so you can see which
step made an error), applies the checks and prints a table per category plus every failure.

## Exchange

* Ours for Turkish → Arabic: [`../data/challenge/tr-ar.jsonl`](../data/challenge/tr-ar.jsonl)
  (44 probes) and Arabic → Turkish: [`../data/challenge/ar-tr.jsonl`](../data/challenge/ar-tr.jsonl) (24).
* Send `probe_types.jsonl` and this README to the other group; they write probes for their pair and run
  `run_probes.py`; we run their probes for their pair too and compare results. Log the exchange below.

| Date | Other group (pair) | Their probes run by us | Our kit run by them | Notes |
|---|---|---|---|---|
| | | | | |
