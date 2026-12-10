# Problems we hit and how we dealt with them

The announcement asks the presentation to "show the problems you hit and how you dealt with them".
These are the ones that changed the project, in the order we met them.

| # | Problem | What we saw | What we did |
|---|---|---|---|
| 1 | The test set favours the pivot | NTREX-128's Turkish and Arabic are both translations *from English*, so references follow English wording and reward the English pivot | Added a Turkish-original challenge set (44 probes, 24 for Arabic → Turkish) with one fact to preserve per item, reported separately |
| 2 | BLEU cannot see the errors that matter | The lecture's museum-loan case: swapping lender and borrower keeps most n-grams | Fact checks per probe, the three-round LLM judge, and a table of the sharpest judge-vs-BLEU disagreements |
| 3 | Names become words | Turkish names are ordinary words: *Yağmur Kaya* → "Rain Rock" (English) → صخرة الأمطار (direct Arabic), *Irmak ve Deniz* → "River and Sea", *Umut Bey* → "Mr. Hope"; Arabic *سعيد ونور* (Said and Nour) → "happy and light guests". Both routes fail (0 of 6 and 0 of 2 names kept) | Name probes in both directions; the "hard language" story in the deck; bonus fix: facts-as-graph name protection |
| 4 | Our checks misread Arabic and Turkish morphology | Arabic proclitics (و، ب، ال) and Turkish suffixes made correct outputs fail, short segments were flagged as the wrong language, "17:00" broke the number parser | Morphology-aware matching, a 5-word minimum for language ID, Turkish and Arabic-Indic number formats; the checker was then frozen with the items |
| 5 | Our first baseline was not the announced one | We had used a CTranslate2 int8 copy of NLLB (3–4× faster on 2-CPU runners), a second model (M2M100) and an extra "oracle" route | Re-ran exactly as announced (Hugging Face transformers, `forced_bos_token_id`, 4 beams), dropped the extras, froze the held-out items first and logged every run; the repository went public for 4-CPU runners. The first run stays in the git history |
| 6 | The judge API changed under us | SDK 2.x has no `temperature` parameter: the first judge run failed on the first call | Removed it; a test now checks every request keyword against the installed SDK |
| 7 | One cut-off reply crashed the judge | After ~20 minutes a reply hit the token limit, the JSON was invalid, the run stopped and the paid calls were lost | Shorter answers requested; a cut-off or invalid reply is retried with a larger limit, otherwise the item counts as "review" (a human checks); judgments are committed even when a run stops, so the next run resumes |
| 8 | "Keep the A/B mapping hidden until all judgments are recorded" | Our first judge mapped A/B to routes as it went | The mapping is now written to a file whose SHA-256 is recorded before the first call; judgment records hold only A/B/tie/review; unblinding happens after the last judgment and checks the hash |
| 9 | Judges agree with themselves | A council of three Claude models would be one vendor | The council now has four vendors (Anthropic, Alibaba, Meta, Mistral AI); we report pairwise κ and drop judges that always agree |
