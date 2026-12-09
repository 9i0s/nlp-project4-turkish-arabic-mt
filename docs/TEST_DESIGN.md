# Test design for Turkish → Arabic (slide 19: "Design the first test for your pair")

A test another group could carry out with this repository alone.

## Decide → write down

| Decide | Our answer |
|---|---|
| **Who needs it?** | Arabic-speaking residents of Türkiye — about 2.2 million Syrians under temporary protection on 31 Oct 2026 (Interior Minister, via Türkiye Today, 18 Nov 2026) — who must read municipal, health, school and disaster notices written in Turkish. **Source variety → target variety:** Turkish (Türkiye) → Modern Standard Arabic. **Domain:** news and public-service notices. **Evidence parallel data are scarce:** OPUS has 58.3 M Arabic–Turkish sentence pairs vs 199.3 M Arabic–English and 197.0 M English–Turkish (ERNIE-Code, Table 8), mostly subtitles and web-mined text; no WMT task covers the pair. |
| **What changes?** | Only the route, on the same held-out messages: direct Turkish → Arabic vs pivot Turkish → English → Arabic, same model and decoding (beam 4). Repeated with two model families (NLLB-200 600M, M2M100 418M) and for the reverse direction. An oracle pivot (human English → Arabic) measures how much the pivot loses in its first leg. |
| **What counts as success?** | (1) **One fact to preserve** per challenge item — e.g. *Müze, tabloyu belediyeye iki yıllığına ödünç verdi*: lender = museum, borrower = municipality, 2 years — checked automatically and by the judge. (2) **A bilingual reviewer** labels 50 held-out items per direction, blind; the LLM judge must reach acceptable Cohen's κ against them before its win rates are trusted. (3) **A reason to request more context**: on items that are ambiguous without context (*O, her sabah çay içer* — he or she?; *Çayı kontrol ettiler* — the tea or the stream?), the correct judge output is "review", and we measure how often the judge says so. |

## Exchange question (slide 19)

*What could change our choice of system if we reversed the direction?* Arabic → Turkish loses
information Turkish does not mark (Arabic grammatical gender, the dual), while Turkish → Arabic must
**add** information Turkish leaves open (gender of *o*, of professions). An English pivot hurts most
where English also drops the information (gender of *o*: English needs "he" or "she"), so the winner can
differ by direction — the same lesson as WMT26 Arabic↔Indonesian, where different systems won each
direction.

## Row for the professor's sheet (Project 4 tab)

| Source language | Target language | Direction | Dataset | Evaluation criteria |
|---|---|---|---|---|
| Turkish (Türkiye) | Arabic (MSA) | Turkish → Arabic (+ Arabic → Turkish) | NTREX-128 (WMT19 news, 1,997 sentences) + own Turkish/Arabic-original challenge sets (44 + 24 items) | BLEU, chrF++ (95% bootstrap CI); Claude LLM-judge, 3 passes, Cohen's κ vs bilingual reviewer; challenge fact checks |
