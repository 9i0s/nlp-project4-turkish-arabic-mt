# Project 4 — Turkish → Arabic: direct vs English-pivot machine translation

**NLP (COE025), İstinye Üniversitesi — final project.** A rare direction with two non-English endpoints,
translated directly and through English on the same frozen held-out messages, with the baseline methods
from the announcement "Project 4: baselines and bonus points" (9 Dec 2026), BLEU as the floor, a
three-round LLM judge checked against a human reviewer with Cohen's κ and case by case, and the bonus points.

```
Turkish (Türkiye)  →  Modern Standard Arabic          main task
Arabic (MSA)       →  Turkish (Türkiye)               bonus: the reverse direction, with its own pivot
```

| Read | What it holds |
|---|---|
| [docs/ANNOUNCEMENT_CHECKLIST.md](docs/ANNOUNCEMENT_CHECKLIST.md) | every line of the announcement and where this repository meets it |
| [results/REPORT.md](results/REPORT.md) | all results: BLEU, chrF++, COMET, error analysis, judge, council, Jev |
| [results/RUN_RECORDS.md](results/RUN_RECORDS.md) | record table of every run: settings, seed, date, model revision, output hashes |
| [results/CALIBRATION.md](results/CALIBRATION.md) | the judge against a human reviewer: κ per direction, how reliable the labels are, every disagreement with our reading |
| [results/JUDGE_VS_METRIC.md](results/JUDGE_VS_METRIC.md) | where the judge and BLEU / chrF++ disagree |
| [results/EXAMPLES.md](results/EXAMPLES.md) | where the routes disagree, with the pivot's English |
| [results/GRAPH.md](results/GRAPH.md), [results/SUBTITLES.md](results/SUBTITLES.md) | bonus experiments |
| [docs/PROBLEMS.md](docs/PROBLEMS.md) | the problems we hit and how we dealt with them |
| [docs/TEST_DESIGN.md](docs/TEST_DESIGN.md) | who needs it, what changes, what counts as success; the row for the professor's sheet |
| [crossgroup/](crossgroup/) | a test another group can run on its own pair |

## Who needs it

About 2.2 million Syrians remained under temporary protection in Türkiye on 31 Oct 2026. They read Arabic;
municipal, health, school and disaster notices are written in Turkish. Parallel data are scarce: OPUS holds
58.3 M Arabic–Turkish sentence pairs against about 199 M for each language with English, which is why
going through English is the standard baseline. Domain: news and public-service notices.

## The baseline, exactly as announced

| Part | This repository |
|---|---|
| Model | `facebook/nllb-200-distilled-600M` from Hugging Face (transformers + PyTorch, float32); one checkpoint for both routes |
| Language tags | `tokenizer.src_lang = "tur_Latn"`; `generate(forced_bos_token_id = <arb_Arab>)` (and the reverse) |
| Direct route | one call, source → target |
| Pivot route | two calls with the same checkpoint, source → `eng_Latn` → target; the English is saved (`pivot_en.txt`) |
| Decoding | beam search, 4 beams, no sampling, both routes; settings, seed 13 and date in [RUN_RECORDS.md](results/RUN_RECORDS.md) |
| Test set | frozen before any output: [data/frozen/MANIFEST.json](data/frozen/MANIFEST.json) (SHA-256 per test set, the calibration and judge subsets); every run verifies it |
| Metric | corpus BLEU on the same items for both routes (sacrebleu, paired document-level bootstrap) |
| Judge | Claude Haiku 5.5, three rounds; A/B mapping written down and sealed (SHA-256) before the first judgment, unblinded after the last |
| Calibration | a reviewer labels 50 frozen items per direction blind, without the judge's answers; Cohen's κ per direction, then every disagreement read |

## Results (1,897 frozen NTREX-128 sentences per direction)

| Direction | Route | Corpus BLEU [95% CI] | chrF++ [95% CI] | COMET-22 |
|---|---|---|---|---|
| Turkish → Arabic | direct | 10.5 [9.6, 11.5] | 37.2 [36.0, 38.4] | 0.787 |
| | English pivot | 11.6 [10.6, 12.7] | 38.5 [37.2, 39.8] | 0.790 |
| | **Δ direct − pivot** | **−1.1 [−1.6, −0.6]**, p < 0.001 | −1.3 [−1.7, −1.0], p < 0.001 | −0.003, p = 0.05 |
| Arabic → Turkish | direct | 9.8 [9.1, 10.6] | 39.1 [38.2, 40.0] | 0.778 |
| | English pivot | 10.9 [10.2, 11.7] | 40.1 [39.1, 41.1] | 0.785 |
| | **Δ direct − pivot** | **−1.1 [−1.5, −0.6]**, p < 0.001 | −1.0 [−1.4, −0.6], p < 0.001 | −0.007, p = 0.001 |

* **On BLEU the English pivot wins by about one point in both directions.** COMET-22 sees a much smaller gap
  and calls Turkish → Arabic a near tie (direct is better on 46% of sentences).
* **Which step made the error** (from the saved English): 14 of the pivot's 19 challenge failures in Turkish →
  Arabic, and 6 of 9 in Arabic → Turkish, are already wrong in the English. On NTREX the pivot gains
  +2.3 chrF++ over direct when its English is good (chrF++ ≥ 70 against the NTREX English) and loses when the
  English is poor (< 40).
* **Both routes fail the same probes:** 24 of 43 (Turkish → Arabic) and 13 vs 14 of 23 (Arabic → Turkish).
  No personal name survives: *Yağmur Kaya* → "Rain Rock" → "صخرة الأمطار"; *Irmak ve Deniz* → "River and Sea";
  Arabic *سعيد ونور* (Said and Nour) → "happy and light guests"; the Arabic dual *الطالبان* ("two students")
  → "Taliban". Gender is invented for *o*, and after a flood warning the teams check the "tea" (*çay* = stream).
* **The LLM judge** (Claude Haiku 5.5, three rounds, 300 frozen items per direction, sealed A/B mapping) prefers
  the pivot for Turkish → Arabic (124 vs 85 wins, 23 ties, 68 to review; sign test p = 0.008) but not
  significantly for Arabic → Turkish (107 vs 88, 32 ties, 73 to review; p = 0.20). Swapping A and B changed
  the winner on about a quarter of items (κ 0.64 and 0.61 between rounds 1 and 2); those go to review. In
  round 3 the judge found the NTREX reference contradicting the source on 40% of items (both were translated
  from English). Judge and chrF++ pick the same winner on 65% and 64% of the items both decide (κ 0.25 and
  0.24): [results/JUDGE_VS_METRIC.md](results/JUDGE_VS_METRIC.md).
* **Calibration** against a human reviewer ([results/CALIBRATION.md](results/CALIBRATION.md)): κ = 0.01 for
  Turkish → Arabic and 0.07 for Arabic → Turkish, chance level, but read before trusting it. The same reviewer's
  three rounds on the same items agree with each other only at chance level (median 3.3 and 6.2 s per item in the
  reported round), and in the 28 disagreements where both sides picked a translation the judge's pick is the
  better one in 22 (close in 5, the reviewer's in 1); in 14 the reviewer's pick has an obvious meaning error, such
  as "home team" rendered as "the domestic employee". So this κ measures the labels, not the judge: calibration
  against a reviewer who reads both languages well is still open. A check that needs no person points the same
  way: on the 12 challenge probes where our rule-based fact check separates the two judged translations, the judge
  picks the one that keeps the fact 10 times and sends 1 to review; in the one it "gets wrong", the check missed a
  currency change from lira to dollars.

## Our answer

**For Turkish → Arabic news and public-service notices, with this checkpoint, we would choose the English
pivot**, because it wins on BLEU and chrF++ (+1.1 and +1.3, p < 0.001) and with the judge (124 vs 85,
p = 0.008), and its saved English shows a reviewer where an error started (14 of 19 pivot errors are already
in the English). We would add the facts-graph step that protects names (NLLB name probes 0/6 → 4/6) and send
every name, number and role to a bilingual reader.

**Our uncertainty:** the gain is small (COMET 0.787 vs 0.790, p = 0.05); NTREX's Turkish and Arabic were both
translated from English, which favours the pivot, and on our Turkish-original probes COMET does not separate
the routes (0.836 vs 0.850, p = 0.26); and the judge still lacks a careful bilingual check
([results/CALIBRATION.md](results/CALIBRATION.md)). **For Arabic → Turkish** we would also take the pivot, with
less confidence: BLEU, chrF++ and COMET favour it, but the judge does not separate the routes (107 vs 88,
p = 0.20).

**What would change our mind:** the direct route matching or beating the pivot on Turkish-original notices, or
a careful bilingual reviewer preferring direct where the judge prefers the pivot. If one call per sentence
matters, our adapter's direct route is level with the pivot on COMET for Turkish → Arabic.

## Bonus points

| Bonus (announcement) | Here |
|---|---|
| Both directions, each with its own pivot | Arabic → Turkish and Arabic → English → Turkish, same recipe |
| Train your own tagged model | LoRA adapter (8.65 M parameters, 1.4%) on the frozen NLLB-200 (FARABI-style), NLLB tags, both directions, 32,000 TED2020 Turkish–Arabic pairs in 290 CPU minutes: [scripts/train_adapter.py](scripts/train_adapter.py), [model card](adapters/nllb600m-tr-ar-lora/README.md). On the 1,897 frozen NTREX sentences it adds +0.9 chrF++ (p < 0.001) and +0.005 COMET (p = 0.001) to the direct route for Turkish → Arabic, reaching the pivot on COMET; no change for Arabic → Turkish; the judge sees no significant difference (89 vs 78 and 71 vs 83 wins) |
| Jev as a judge next to the LLM judge | jev-1.14.0 on the same items and rounds; below 0.9 confidence → review. Mean confidence 0.53: Jev decides about 10% of items alone and agrees with Claude on all of them ([REPORT.md](results/REPORT.md#4-llm-as-judge)) |
| A council of judges from different vendors | Claude (Anthropic) + Qwen2.5 7B (Alibaba), Llama 3.1 8B (Meta), Mistral 7B (Mistral AI) via llama.cpp; majority vote, Fleiss' and pairwise κ, redundant judges flagged. No pair agrees too much (highest κ 0.23), but the open models pick the translation shown first 81–100% of the time, fail the swap round and send their verdicts to review: the majority is review on 52 and 57 of 60 items, Fleiss' κ −0.02 ([REPORT.md](results/REPORT.md#4-llm-as-judge)) |
| Facts as a graph | the source becomes a graph (entities, relations, properties) before translation; graph-guided NLLB (names protected) and Claude with vs without the graph. NLLB name probes 0/6 → 4/6; Claude 39 → 42 of 43 checks ([GRAPH.md](results/GRAPH.md)) |
| Subtitle translation | 22 original Turkish scenes with a reveal in the last cue; line by line vs whole sentence vs reveal-aware NLLB vs Claude. Spoiled scenes: whole sentence 10, reveal-aware 4, Claude 0 ([SUBTITLES.md](results/SUBTITLES.md)) |
| A hard language | Turkish (and Arabic) personal names are ordinary words: NLLB keeps 0 of 8 such names on either route ([PROBLEMS.md](docs/PROBLEMS.md)); the graph bonus is the fix |
| Cross-group test | [crossgroup/](crossgroup/): probe types, format, runner for any NLLB pair |

## Run it

Everything runs on GitHub Actions (Actions tab → workflow → *Run workflow*), in this order:

| Workflow | What it does | Needs |
|---|---|---|
| `translate` | downloads the model from Hugging Face, translates every route in parallel shards, scores, analyses, writes the run records, commits `results/` | nothing |
| `judge` | the three-round Claude judge with the sealed mapping; Jev next to it | secrets `ANTHROPIC_API_KEY`; `TYPESAFE_API_KEY` for Jev |
| `council` | the open-weights council members (llama.cpp), then majority vote and κ | nothing (the Claude member comes from `judge`) |
| `adapter` | trains the LoRA adapter on the frozen baseline; then `translate` with `systems=nllb600m_adapter` | nothing |
| `bonus` | facts as a graph, subtitles | `ANTHROPIC_API_KEY` |
| `comet` | COMET-22 | nothing |
| `tests` | unit tests | nothing |

Locally (keys only from the environment, never committed):

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt -r requirements-mt.txt
python scripts/prepare_data.py && python scripts/freeze_testset.py --check
python scripts/translate.py --system nllb600m --direction tur_Latn-arb_Arab --limit 8
python scripts/score.py && python scripts/analyze.py && python scripts/make_report.py
python scripts/judge.py --dry-run            # the judge plumbing with an offline mock
```

## Team actions

* Fill the Project 4 tab of the professor's sheet ([row to paste](docs/TEST_DESIGN.md#sheet-row)); the pair counts in both orders.
* A reviewer who reads both languages well labels the 50 + 50 calibration items on the review desk (or in `review/calibration_*.csv`), reading every item; the current labels could not calibrate the judge ([results/CALIBRATION.md](results/CALIBRATION.md)).
* Check the challenge-set and subtitle references (drafted with Claude) and the team names on the slides.
* Optional: exchange the cross-group test with another group.

## Data and licences

NTREX-128 (CC BY-SA 4.0); TED2020 Turkish–Arabic from OPUS for adapter training only, not redistributed
(CC BY-NC-ND 4.0); NLLB-200 (CC BY-NC 4.0). Challenge and subtitle sets: written for this project.
