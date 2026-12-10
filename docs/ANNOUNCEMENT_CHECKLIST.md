# The announcement, line by line

Blackboard announcement "Project 4: baselines and bonus points" (Yiğit Bekir Kaya, 9 Dec 2026). Each row
quotes the requirement in short and says where this repository meets it. Where we first did something
else, the last column says what we changed and why.

## Before you start: fill the sheet

| Requirement | Where | Status |
|---|---|---|
| Project 4 tab: source language, target language, data set (+ evaluation criteria) | Row to paste: [`TEST_DESIGN.md`](TEST_DESIGN.md#sheet-row) | **Team action** (fill before presenting; a missing row lowers the grade) |
| Each pair belongs to one group, in both orders | Turkish–Arabic (both directions) | **Team action**: check the pair is still free |

## Baselines: every group must do these

| # | Requirement | Where in this repository | Notes / what we changed |
|---|---|---|---|
| 1 | Rare direction, two non-English endpoints, start from a problem (who needs it) | `config.yaml` (Turkish (Türkiye) → Modern Standard Arabic); [`TEST_DESIGN.md`](TEST_DESIGN.md): Syrians under temporary protection in Türkiye read Arabic, public notices are in Turkish | – |
| 2 | Compare two approaches on the same inputs: pivot (source → English → target) and direct (source → target) | Routes `direct` and `pivot` in `src/mt4/translate.py`, run on the same frozen items | – |
| 3 | BLEU as the floor: report it, then go beyond it | Corpus BLEU first in `results/REPORT.md` and the deck; beyond: chrF++, document-level bootstrap CIs, paired tests, challenge-set fact checks, LLM judge, judge-vs-BLEU disagreements (`results/JUDGE_VS_METRIC.md`) | – |
| 4 | LLM judge, three rounds: (1) names hidden, source shown, answer A, B, tie or review; (2) fresh session, A and B swapped; (3) reference revealed, flag every conflict for bilingual review | `scripts/judge.py`, `src/mt4/judge/protocol.py` (rounds 1–3, `bilingual_review` flag) | Round-2 inconsistency → review (position bias); final vs round-3 conflicts, judge "review" and reference errors are all flagged |
| 5 | Calibrate: independent bilingual decisions on held-out items, per direction; Cohen's kappa; read the disagreements | 50 frozen calibration items per direction; review desk (blind, no judge answers); `scripts/review_agreement.py` → `results/CALIBRATION.md` lists every disagreement | **Done, with a caveat**: κ 0.01 (Tr→Ar) and 0.07 (Ar→Tr) against a team member; reading the 28 decisive disagreements, the judge's pick is better in 22 and the reviewer's pick has an obvious error in 14, and the reviewer's three rounds agree with each other only at chance level, so the κ measures the labels, not the judge. A careful bilingual reviewer is still needed; the fact checks agree with the judge on 10 of 12 probes |
| 6 | Tell the story; show the problems you hit and how you dealt with them | Slide deck ("Problems we hit and how we dealt with them"); [`PROBLEMS.md`](PROBLEMS.md) | – |

## Baseline methods

| Part | Announced method | This repository | What we changed and why |
|---|---|---|---|
| Model | `facebook/nllb-200-distilled-600M` from Hugging Face; one many-to-many checkpoint for both routes | `config.yaml` `systems.nllb600m`, loaded with `transformers` (PyTorch, float32); the resolved model commit is recorded per run | Our first run used a CTranslate2 int8 copy of the same checkpoint (faster on CPU) and a second model (M2M100). Both removed to follow the announcement exactly; the first run stays in the git history |
| Language tags | NLLB codes; source code on the tokenizer; target code forced as first token (`forced_bos_token_id`) | `HFTranslator.translate`: `tokenizer.src_lang = tur_Latn`, `generate(forced_bos_token_id=<arb_Arab>)` | – |
| Direct route | One call: source → target | `run_routes`, route `direct` | – |
| Pivot route | Two calls with the same checkpoint, via `eng_Latn`; save the English | `run_routes`: `pivot_en.txt` (call 1) and `pivot.txt` (call 2); "which step made the error" table in the report | We also had an "oracle" route (human English → target); removed, the saved English now answers the question |
| Decoding | Beam search, 4 beams, same for both routes; record settings, seed and date | `config.yaml` `decoding` (num_beams 4, no sampling); `results/RUN_RECORDS.md` (settings, seed 13, start/end time, model commit, library versions, output hashes) | – |
| Test set | Freeze the held-out items before looking at any output; both routes on the same items | `data/frozen/MANIFEST.json` (SHA-256 per test set, calibration and judge subsets), committed before the baseline run; every run verifies it | – |
| Metric | Corpus BLEU on the same items for both routes | `scripts/score.py` (sacrebleu corpus BLEU + paired bootstrap) | – |
| Judge | Three rounds; write the A/B mapping down and keep it hidden until all judgments are recorded | `protocol.seal_mapping` writes the mapping and its SHA-256 before the first call; records hold only A/B/tie/review; `protocol.unblind` runs after the last judgment and checks the hash; times in `results/RUN_RECORDS.md` | First judge run crashed on a cut-off reply; replies are now retried and otherwise counted as review |
| Calibration | Reviewer judges a held-out subset without the judge's answers; kappa per direction | Review desk + `review/calibration_*.csv` (A/B hidden, no judge output shown); kappa per direction in `results/CALIBRATION.md` | Labels from a team member in three rounds, all at chance level and inconsistent with each other; reported with our reading of every disagreement |
| Record tables | Log every run | `results/RUN_RECORDS.md` (translation, judge and adapter-training runs) | – |

## Bonus points

| Bonus | Where | Status |
|---|---|---|
| Both directions, with its own pivot baseline | Arabic → Turkish and Arabic → English → Turkish, same recipe | Done |
| Train your own tagged model (or a small adapter on a frozen model, as FARABI did), compare with the NLLB baseline | `scripts/train_adapter.py`: LoRA adapters on frozen NLLB-200, NLLB language tags, both directions, TED2020 Turkish–Arabic; compared on the frozen items (BLEU, chrF++, COMET, judge) | Done: Turkish → Arabic +0.9 chrF++ (p < 0.001) and +0.005 COMET over the direct baseline, level with the pivot on COMET; Arabic → Turkish unchanged; judge: no significant difference |
| Jev as a judge next to the LLM judge | `scripts/judge.py --judge jev` (same items and rounds; review below the confidence threshold); kappa vs the LLM judge and vs the reviewer | Done: jev-1.14.0, 1,935 calls; decides about 10% alone at confidence ≥ 0.9 and agrees with Claude on all of them |
| Council of judges from different vendors; most common choice; kappa between judges; drop judges that always agree | `council` workflow: Claude Haiku 5.5 (Anthropic) + Qwen2.5 7B (Alibaba), Llama 3.1 8B (Meta), Mistral 7B (Mistral AI) via llama.cpp; `scripts/council.py`: majority vote, Fleiss' and pairwise Cohen's kappa, redundant pairs | Done: no redundant pair (highest κ 0.23); the open models fail the swap test (pick the first-shown translation 81–100%), so the majority is review on 52 and 57 of 60; Fleiss' κ −0.02 |
| Facts as a graph before translating | `scripts/graph_bonus.py`: graph (entities, relations, properties) extracted from the source first; graph-guided NLLB (names protected) and Claude with vs without the graph | Done: NLLB name probes 0/6 → 4/6; Claude 39 → 42 of 43 checks; judged against the baseline ([`GRAPH.md`](../results/GRAPH.md)) |
| Subtitle translation without spoiling the reveal | `data/subtitles/tr-ar.jsonl` (22 scenes), `scripts/subtitles_bonus.py`: line by line vs sentence vs reveal-aware NLLB vs Claude | Done: spoiled scenes 10 (whole sentence) → 4 (reveal-aware); Claude 0 ([`SUBTITLES.md`](../results/SUBTITLES.md)) |
| A hard language (names) | Turkish personal names are ordinary words (Barış "peace", Doğan "falcon", Yağmur "rain"); name probes in both directions, the trouble shown in the deck; graph-protected names as the fix | Done (deck) |
| Cross-group test | [`../crossgroup/`](../crossgroup/): probe types, format and a runner for any NLLB pair | Kit ready; **team action**: exchange with another group |
