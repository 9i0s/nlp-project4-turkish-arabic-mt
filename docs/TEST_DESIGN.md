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

Fill it before presenting (a group without its row gets a lower grade; last time a group forgot the data
set). The pair counts in both orders, so check that nobody has Arabic–Turkish yet.

| Source language | Target language | Data set | Evaluation criteria |
|---|---|---|---|
| Turkish (Türkiye) | Arabic (Modern Standard Arabic) | NTREX-128 (WMT19 news, 1,997 sentences; 1,897 frozen test items) + our Turkish-original challenge set (44 items) | Corpus BLEU (floor) + chrF++ with 95% CIs; LLM judge (Claude Haiku 5.5), 3 rounds, Cohen's κ vs a bilingual reviewer per direction; fact checks. Bonus: Arabic → Turkish, adapter on frozen NLLB, Jev, council, facts graph, subtitles |
