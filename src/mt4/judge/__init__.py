"""LLM-as-judge following the lecture protocol (01:21-01:27).

Pass 1  blind      : source + A + B, system names hidden -> participants, actions, details; A/B/tie/review
Pass 2  swap       : same item, A and B swapped, fresh request -> the same text must win (position bias)
Pass 3  reference  : the professional reference is revealed -> re-check; conflicts go to bilingual review
Calibration        : Cohen's kappa against a bilingual reviewer on held-out items, in each direction
Bonus              : council of judges (Fleiss' kappa), JEV cascade (accept when confident, escalate when unsure)
"""
