# Calibration: the judge against the bilingual reviewer

Judge `claude-haiku-5-5`, baseline `nllb600m`, direct vs pivot on the held-out calibration items (50 frozen items per direction, listed in `data/frozen/MANIFEST.json`). The reviewer labels them blind, without the judge's answers, on the review desk or in `review/calibration_*.csv`.

**Status: pending for both directions.** There are no usable labels from a bilingual reviewer yet, so this file reports no reviewer kappa there. We use labels only from a reviewer who reads both languages well and has read each item.

## Meanwhile: checks on the judge that need no person

* **Position bias (round 1 vs round 2, A and B swapped):** Turkish → Arabic κ = 0.64 (78% same choice); Arabic → Turkish κ = 0.61 (76% same choice).

* **Judge vs rule-based fact checks:** on the 12 challenge probes where exactly one of the two translations keeps the checked fact (all judged comparisons, both directions), the judge picks that translation 10 times, sends 1 to review and disagrees 1 time(s). Reading the items where they differ:

  * `tr-ar-02` (adapter, Turkish → Arabic): check prefers adapter, judge review. A fair call: both say the municipality borrowed two paintings. The baseline uses the Arabic dual (لوحين, with a gender slip), which our number check does not count as 2; the judge said tie in round 1, changed its choice after the swap, so the item went to review.
  * `tr-ar-34` (adapter, Turkish → Arabic): check prefers adapter, judge baseline. The judge is right and the check is wrong. The adapter keeps 1,250.50 but turns Turkish lira into US dollars (دولار أمريكي), which a number-only check cannot see. The baseline keeps the amount and the lira but writes 1،250.50 with an Arabic comma, which our number parser does not read (the same gap fails tr-ar-34 on both baseline routes equally).

* **Other judges:** Jev and the council of four vendors, with their kappa against Claude, are in `results/REPORT.md` (section 4).

