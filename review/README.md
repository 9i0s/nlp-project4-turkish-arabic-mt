# Bilingual calibration (required: Cohen's kappa against the LLM judge)

`calibration_<direction>.csv` holds 50 held-out NTREX items per direction, created by
`scripts/make_review_sheet.py` after the translate workflow. Two candidate translations per row,
in random A/B order; you do not know which one is the direct or the pivot output.

1. Open the CSV in Excel or Google Sheets (UTF-8).
2. For each row read the **source** first: who does what to whom, numbers, dates, names, negation.
3. Fill `label (A/B/tie/review)`:
   * `A` or `B` — that candidate keeps the meaning clearly better;
   * `tie` — equally good or equally flawed;
   * `review` — you cannot decide without more context.
4. Do not open `calibration_key.json` before you finish (it reveals which route is A or B).
5. Commit the filled CSVs; the `judge` workflow (or `python scripts/review_agreement.py`) reports
   Cohen's kappa with a 95% CI and lists every disagreement for inspection.
