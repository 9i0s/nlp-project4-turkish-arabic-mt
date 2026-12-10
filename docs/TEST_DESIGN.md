# Test design for Turkish → Arabic (slide 19: "Design the first test for your pair")

A test another group could carry out with this repository alone.

## Decide → write down

| Decide | Our answer |
|---|---|
| **Who needs it?** | Arabic-speaking residents of Türkiye — about 2.2 million Syrians under temporary protection on 31 Oct 2026 (Interior Minister, via Türkiye Today, 18 Nov 2026) — who must read municipal, health, school and disaster notices written in Turkish. **Source variety → target variety:** Turkish (Türkiye) → Modern Standard Arabic. **Domain:** news and public-service notices. **Evidence parallel data are scarce:** OPUS has 58.3 M Arabic–Turkish sentence pairs vs 199.3 M Arabic–English and 197.0 M English–Turkish (ERNIE-Code, Table 8), mostly subtitles and web-mined text; no WMT task covers the pair. |
| **What changes?** | Only the route, on the same frozen held-out messages: direct Turkish → Arabic (one call) vs pivot Turkish → English → Arabic (two calls), with the announced baseline: `facebook/nllb-200-distilled-600M` from Hugging Face, source code on the tokenizer, target code forced as the first token, beam search with 4 beams on both routes. The pivot's English is saved, so each pivot error can be traced to step 1 or step 2. Repeated for the reverse direction (bonus). |
| **What counts as success?** | (1) **One fact to preserve** per challenge item — e.g. *Müze, tabloyu belediyeye iki yıllığına ödünç verdi*: lender = museum, borrower = municipality, 2 years — checked automatically and by the judge. (2) **A bilingual reviewer** labels 50 held-out items per direction, blind; the LLM judge must reach acceptable Cohen's κ against them before its win rates are trusted. (3) **A reason to request more context**: on items that are ambiguous without context (*O, her sabah çay içer* — he or she?; *Çayı kontrol ettiler* — the tea or the stream?), the correct judge output is "review", and we measure how often the judge says so. |

## Exchange question (slide 19)

*What could change our choice of system if we reversed the direction?* Arabic → Turkish loses
information Turkish does not mark (Arabic grammatical gender, the dual), while Turkish → Arabic must
**add** information Turkish leaves open (gender of *o*, of professions). An English pivot hurts most
where English also drops the information (gender of *o*: English needs "he" or "she"), so the winner can
differ by direction — the same lesson as WMT26 Arabic↔Indonesian, where different systems won each
direction.

<a id="sheet-row"></a>
## Row for the professor's sheet (Project 4 tab)

Filled on 10 Dec 2026 in the professor's sheet "NLP Datasets and Tasks", tab P4, row 16 (team AEK). A group
without its row gets a lower grade. The pair counts in both orders, and no other group had Turkish–Arabic
in either order. The tab's columns and our row as it stands on the sheet:

| Language (Source) | Language (Target) | dataset | Corpus Size (parallel sentences) |
|---|---|---|---|
| Turkish | Arabic | NTREX-128 (WMT19 news test, human-translated into both languages) + our Turkish-original and Arabic-original challenge sets (fact probes) + TED2020 v1 Arabic–Turkish from OPUS (adapter training only)<br>Evaluation: corpus BLEU (floor) and chrF++ with 95% CIs, plus COMET-22; LLM judge (Claude Haiku 5.5), 3 rounds, Cohen's κ against a bilingual reviewer per direction; fact checks on the challenge probes | 1,997 NTREX pairs (100 dev / 1,897 frozen test); 44 Tr→Ar + 24 Ar→Tr challenge probes; TED2020: 370,936 raw pairs, 335,578 after cleaning, 60,000 sampled for the LoRA adapter |

The lecture also asks for the evaluation criteria. The tab has no column for them, so they are on a second
line of the data-set cell. Bonus work, not on the sheet: Arabic → Turkish, adapter on frozen NLLB, Jev,
council, facts graph, subtitles.
