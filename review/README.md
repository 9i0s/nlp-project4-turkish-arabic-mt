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

**Easier: the review desk.** A private web page with the same 100 items (one at a time, Arabic shown
right to left, keys 1–4) is published as a Claude artifact owned by the repository owner. Labels typed
there are saved per reviewer, and Claude can read them back to run `scripts/review_agreement.py`.

**Rounds.** The desk saves each round under its own ids and opens empty, ignores a choice made in an
item's first 3 seconds (a held key cannot skip ahead), and records the seconds each item took. A team
member labelled the items in three rounds on 10 Dec (`labelling_rounds.json`: timing, κ against the judge,
and agreement between rounds); round 3 is in `labels_*.csv`. Our reading of every disagreement where both
sides picked a translation is in `disagreement_reading.json`. Label in order without skipping, at least the
first 25 per direction. Then:

    python scripts/desk_labels_to_csv.py desk_labels.jsonl     # the desk's "labels" documents, one per line
    python scripts/review_agreement.py --reviewer "Name (languages)"

The first writes `labels_<direction>.csv` (item_id, label, notes, seconds) and says whether the labelled
items are the first N in the frozen order; the second reports Cohen's κ, the median time per item, κ without
the items discussed in chat before rounds 2 and 3, and every disagreement with our reading in
`results/CALIBRATION.md`.
