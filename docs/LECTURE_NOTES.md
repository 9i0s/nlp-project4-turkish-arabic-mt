# NLP Final Lecture (Week 12) — Notes & Project 4 Requirements

Editable copy: the Claude doc "NLP Final Lecture (Week 12) — Notes & Project 4 Requirements".
Timestamps (hh:mm) refer to the lecture recording. The full transcript stays with the team and is not
published here, because it contains the lecturer's and classmates' words.

The professor's follow-up announcement on Blackboard ("Project 4: baselines and bonus points",
9 Dec 2026) fixes the baseline methods; [`ANNOUNCEMENT_CHECKLIST.md`](ANNOUNCEMENT_CHECKLIST.md) maps
each line of it to what this repository does.

**Status on 10 Dec 2026:** every baseline and all eight bonuses have run; the results are in
[`results/REPORT.md`](../results/REPORT.md). The calibration κ against a team member is in, but
reading the disagreements shows the labels cannot calibrate the judge (see `results/CALIBRATION.md`). Still
open: a careful bilingual reviewer and the team names on the slides (the professor's sheet row was filled on 10 Dec).
The lecture decks themselves (Week 11 and 12, received 10 Dec) were checked line by line: see the
last section of [`ANNOUNCEMENT_CHECKLIST.md`](ANNOUNCEMENT_CHECKLIST.md). The status
columns below were brought up to date on 10 Dec; the lecture notes themselves are from 7–9 Dec.

## At a glance

The last lecture finished machine translation and set Project 4: translate one rare non-English pair
two ways (direct and through English) and prove which is better with BLEU plus a calibrated LLM judge.
Final presentations are next week.

| Item | Detail |
| --- | --- |
| Course | NLP, İstinye Üniversitesi — Yiğit Bekir Kaya |
| Lecture | Week 12, Machine Translation part 2 — 7 Dec 2026, 1 h 47 min (break 00:31–00:53) |
| Slide deck | "week12-project4-lecture-90min", 19 slides (not yet uploaded at lecture time) |
| Project 4 due | Presentation in next week's session (week of 14 Dec 2026) |

What matters most:

1. **The task:** pick a rare direction with two non-English endpoints, write it as an arrow (for us:
   Turkish → Arabic), and compare a **direct** model with an **English pivot** (source → English →
   target) on the same held-out messages.
2. **Evaluation:** BLEU is only the baseline. An **LLM-as-judge is required**, and whenever you use one
   you must report **Cohen's kappa** against bilingual decisions.
3. **Judge protocol:** blind A/B with the source visible → swap A and B in a fresh session → reveal the
   reference; conflicts go to a bilingual reviewer.
4. **Bonus points:** the reverse direction, a multilingual target-tag model, the JEV judge, a council of
   judges, a hard language with a problem story.
5. **Admin:** fill the professor's sheet (pair, dataset, evaluation) before presenting; the unordered pair
   must be unique across groups. Error-analysis tables and confidence intervals are expected in the repo
   and the talk.

## Lecture content: how MT methods evolved

| Time | Method | Core idea | Lecture example | Weakness it exposes |
| --- | --- | --- | --- | --- |
| 00:00 | Word-for-word | Each word gets a partner | Dutch *Het water kookt* → German *Das Wasser kocht* works | Idioms break: *Het regent pijpenstelen* ("raining pipe stems") must become *Es regnet in Strömen* ("it's pouring") |
| 03:51 | Phrase-based SMT | Phrase table + target language model; rank candidates that fit the source and "sound German" (P(y)); decoder searches phrase combinations | Group *Het regent pijpenstelen*, choose *Es regnet in Strömen* | Hand-built tables are costly and go stale; unseen expressions fall back to stitching words |
| 09:35 | LSTM encoder–decoder | Encoder compresses the source into one final summary; decoder writes from it | Arabic *ghadan faqaṭ* (tomorrow only) → Turkish *yalnızca yarın* (only tomorrow) | One summary vector; weak on long sequences |
| 12:46 | Teacher forcing | During training feed the reference word, not the model's guess | Dutch *Zij zingt* (she sings): a wrong first guess *Wij* would drift to *Wij zingen* (we sing) | At generation there is no reference: an early mistake compounds (exposure bias) |
| 18:01 | Bahdanau attention | Keep every source position; at each target step re-weight them | *ghadan faqaṭ yā Sāmī*: look back to *ghadan* for the date, to *Sāmī* for the name | "You will use it in your projects" |
| 20:03 | ASR parallel | CTC reads frames in order and cannot reorder; Whisper encodes then generates with attention | Persian *man chāy minusham* (I tea drink) → *Ich trinke Tee* | Monotonic models fail when word order differs |
| 22:41 | Transformer | Encoder self-attention; masked self-attention over the target prefix; cross-attention to the source; loop until the end token | Persian *cherāgh rowshan ast* → *Das Licht ist an* | No end token → endless repetition (small local LLMs) |
| 53:51 | Greedy vs beam search | Greedy keeps the single best token; beam keeps k paths and compares completions | German *Still!* → Turkish *Sus!* (greedy) vs *Sessiz ol!* (beam, k=2) | Preferred wording still needs a meaning check |
| 58:08 | Multilingual target tags | One shared model; a tag such as `<de>` or `<nl>` chooses the destination | Persian *barf* (snow) → *Schnee* / *sneeuw* | Precursor of instruction tuning and prompting |

Two side remarks: Turkish is verb-final, so a subtitle translated chunk by chunk can spoil an English
"dramatic reveal" (01:13; subtitle translation is a bonus topic). Datasets list Azerbaijani separately
even though he calls it Azerbaijan Turkish, so search official datasets under "Azerbaijani" (01:38).

## Evaluation: why BLEU is not enough and how to judge

BLEU only counts shared word sequences, so it rewards a translation that copies the reference's words
even when it reverses who did what. Morphologically rich languages (Arabic, Turkish) and pairs that do
not align word-for-word make it worse (01:06).

**The museum loan test (01:09–01:21).** Source: *Müze, tabloyu belediyeye iki yıllığına ödünç verdi.*
Reference: "The museum lent the painting to the city for two years."

| Candidate | Text | BLEU | Event roles |
| --- | --- | --- | --- |
| A | For two years, the municipal government borrowed the artwork from the museum. | Lower | Correct: lender museum, borrower city, 2 years |
| B | The city lent the painting to the museum for two years. | Higher | Wrong: the city becomes the lender |

The fix is an event frame (a small knowledge graph): LOAN of the painting — lender *müze*, borrower
*belediye*, duration *iki yıllığına*. A reviewer compares frames, not word overlap.

**The judge protocol (01:21–01:27).** Hide system names, keep the source visible, three passes per item:

| Pass | Judge sees | Judge does | Failure it catches |
| --- | --- | --- | --- |
| 1. Read the source | Source, A, B | Marks participants, actions, details; answers A, B, tie or review | Meaning errors BLEU misses |
| 2. Swap A and B | Same, positions swapped, fresh session | Must pick the same text again | Position bias |
| 3. Reveal the reference | Source, A, B, reference | Re-checks against the source; flags a conflict for bilingual review | Judge errors and bad references |

- **Calibration is mandatory:** compare the judge with independent bilingual decisions on held-out
  items, in each direction, and report **Cohen's kappa**. Inspect disagreements before trusting scores.
- **"Review" is a correct answer** when the source is ambiguous. *They examined the seal* fits both
  *mührü* (official seal) and *foku* (the animal); "The veterinarian arrived" supports *fok*, "The
  notary certified the deed" supports *mühür*. Score the judge on this too ("evals").
- **Confidence:** LLM-stated confidence is not calibrated. **JEV** (TypeSafe AI's hosted judge) returns
  label probabilities, so low confidence can route to a human; about $0.044 per 1,000 judgments, 0.15 s
  median latency ([JEV-as-a-Judge, 2026](https://www.alphaxiv.org/abs/2609.26550.md)). Extra grades.
- **Council (bonus):** several judges (GPT-6 Astra, Claude, Kimi…) vote on the ordering; report kappa
  between them, and prefer judges that do not agree too much. Avoid Claude Fable as a judge: too expensive.
- **Expert distillation:** use the expensive judge only at training time to teach a cheap system.

**Other failure types he wants in error analysis (01:32–01:41).**

| Failure | Lecture case | What to check |
| --- | --- | --- |
| Name read as words | Hy-MT2 rendered the name Xia Yuyu as "The summer rains touched the hearts…"; Hy-MT3 (Tencent, 23 Nov 2026) kept it | Named entities survive |
| Gender added | Turkish *O içer* → Belgian Dutch: Gemini 3.1 Pro *Hij drinkt* (male); Claude Sonnet 4.5 *Hij/Zij drinkt* | Gender-neutral source stays open or is flagged |
| Wrong output language | QwenMT copied *O içer* unchanged; the benchmark checker (Last Translation Benchmark v1, item 1627) accepted it | Output language, not just meaning |
| Meaningless BLEU | Copied names give BLEU above zero for nonsense output | Drop broken systems from the benchmark |

**Direction matters (01:05).** At WMT26 Arabic↔Indonesian the best systems differ by direction:
NERDS_NITS won Arabic → Indonesian (30.51 BLEU) and FARABI won Indonesian → Arabic (18.72 BLEU) by
freezing a multilingual Transformer and training a small adapter. Scores from opposite directions are
not comparable.

## Project 4: every requirement he stated

The baseline is a direct-vs-pivot comparison scored with BLEU and a kappa-calibrated LLM judge;
everything else earns extra points. The uploaded slides are the primary instructions; a Blackboard
announcement may come late (01:43).

**Required**

| # | Requirement | What he said | Time | Where in this repo |
| --- | --- | --- | --- | --- |
| 1 | Pair work | "Work with a partner" (slide 19) | 01:41 | team names on the slides (team action) |
| 2 | Rare direction, two non-English endpoints, written as an arrow | Name the variety (Netherlands vs Belgian Dutch) | 01:03, 01:05, 01:36 | `config.yaml` (Turkish (Türkiye) → MSA) |
| 3 | Direct model | Source → target directly | 01:04 | route `direct` |
| 4 | English pivot baseline | "You need to at least do Arabic → English → Indonesian too as a baseline" | 01:04, 01:09 | route `pivot` (English saved) |
| 5 | Same held-out messages | Two systems or routes translating the same held-out messages | 01:41 | NTREX test + challenge sets |
| 6 | BLEU as the floor | "BLEU score is a baseline for your evaluations. You need to go above that." | 01:42 | `scripts/score.py` (BLEU, chrF++), `scripts/comet_score.py` (COMET-22) |
| 7 | LLM-as-judge | "You need to include LLM-as-judge. That's a baseline." | 01:06, 01:24 | `scripts/judge.py` |
| 8 | Cohen's kappa | Whenever an LLM judge is used; calibrate on held-out items in each direction | 01:26 | `scripts/review_agreement.py` (κ against a team member: 0.01 and 0.07; the labels did not hold up when read, see `results/CALIBRATION.md`); swap κ in `judge.py` |
| 9 | Error analysis in the repo | Example tables; why a model did worse; output language; drop nonsense systems | 01:40 | `scripts/analyze.py`, `results/REPORT.md` |
| 10 | Metric depth and CIs | Explain metric details; report confidence intervals | 01:35, 01:41 | bootstrap CIs, paired tests, Wilson CIs |
| 11 | Test design | Who needs it; what changes; what counts as success | slide 19 | README, `docs/TEST_DESIGN.md` |
| 12 | Professor's sheet | Source, target, dataset, evaluation criteria before presenting; unordered pair unique | 01:44–01:46 | filled 10 Dec: tab P4, row 16 (team AEK); what we entered is in `docs/TEST_DESIGN.md` |
| 13 | Final presentation | Next week; tell the story of your problem, not just scores | 01:35, 01:46 | slide deck (28 slides, ending with our answer) and a 5-slide version |

**Bonus**

| Bonus | What he said | Time | Status here |
| --- | --- | --- | --- |
| Reverse direction | "Another task, so I will give you bonus" (with its own pivot baseline) | 01:09, 01:46 | done: Arabic → Turkish |
| Multilingual target-tag model | "Extra points, because it's much harder" | 01:04 | done: LoRA adapter on the frozen NLLB-200 with NLLB tags, both directions, compared with the baseline |
| JEV as the judge | "If you do it with JEV, you will get extra grades" | 01:23 | done: jev-1.14.0 next to the Claude judge, same items and rounds |
| Council of judges | Several LLMs vote; kappa between them | 01:27 | done: Claude, Qwen 2.5, Llama 3.1, Mistral; majority vote, Fleiss' and pairwise κ |
| Cross-group testing | Another group runs your test (optional) | 01:42 | kit in `crossgroup/`; the exchange with another group is a team step |
| Hard language with a story | e.g. Chinese names; show the trouble | 01:34 | done: names that are ordinary words (*Yağmur Kaya*), 0 of 8 kept, shown in the deck |
| Subtitle translation | Verb-final reveals make it much harder | 01:15 | done: 22 scenes; reveal-aware beam choice |
| Facts as a graph | Entities, relations, properties | 01:12 | done: graph first, names protected, with NLLB and Claude |

On datasets: as in the ASR project you pick one dataset, now with two non-English languages, and you
record it in the sheet (01:44).

## Before the presentation (assumed Mon 14 Dec 2026)

- [x] Check the pair is still free in the professor's sheet and add our row (done 10 Dec: tab P4, row 16, team AEK)
- [ ] Agree the pair with the partner and name the bilingual reviewer
- [x] Add `ANTHROPIC_API_KEY` as a GitHub repository secret, then run the `judge` workflow (done 9 Dec)
- [x] Calibration κ computed per direction and every decisive disagreement read (10 Dec)
- [ ] A reviewer who reads both languages well labels the 50 + 50 calibration items (blind A/B/tie/review)
  on the review desk page, or in `review/calibration_*.csv`
- [ ] Review the challenge-set references in `data/challenge/` (drafted by Claude)
- [x] Watch Blackboard for the Project 4 announcement (received 9 Dec)
- [x] Lecture slides received (10 Dec) and checked line by line (`ANNOUNCEMENT_CHECKLIST.md`, last
  section). The slides put the record templates in `PROJECT_4_BRIEF.md`, which we have not seen;
  `results/RUN_RECORDS.md` follows the worked records on study slides 43–44
- [ ] Get `PROJECT_4_BRIEF.md` and compare its record tables with `results/RUN_RECORDS.md`
- [ ] Rehearse: who needs it, which route wins, where BLEU and the judge disagree

Open questions: exact slot, length and grading weights ("metrics technical depth" is one criterion);
he said he would add the "third project" tab to the sheet (the 9 Dec announcement confirms a Project 4 tab);
the JEV key was added on 10 Dec.
