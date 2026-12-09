"""Prompts and the JSON schema for the three judging passes."""
from __future__ import annotations

VERDICTS = ["A", "B", "tie", "review"]

SYSTEM = (
    "You are a meticulous bilingual reviewer of {src} to {tgt} translations at a public-service "
    "translation desk. You compare two anonymous candidate translations of the same source text. You do "
    "not know which system produced which candidate, and the order of the candidates carries no "
    "information. You judge meaning first and fluency second."
)

_BLIND = """Source text ({src}):
<source>
{source}
</source>

Candidate A ({tgt}):
<candidate_a>
{a}
</candidate_a>

Candidate B ({tgt}):
<candidate_b>
{b}
</candidate_b>
{reference_block}
Work in this order:
1. From the SOURCE alone, list the participants (people, organisations, objects), the actions (who does what to whom) and the details that must survive translation: numbers, dates, times, amounts, names, negation, and modality such as "may", "must" or "apparently".
2. Check candidate A, then candidate B, against that list. Note role swaps (for example lender and borrower reversed), omissions, additions, wrong word senses, personal names translated as ordinary words, idioms translated word for word, wrong or mixed output language, untranslated copies of the source, and repeated phrases.
3. Give your verdict:
   - "A" if A conveys the meaning of the source clearly better than B;
   - "B" if B does;
   - "tie" if they are equally good or equally flawed;
   - "review" if you cannot decide responsibly, for example because the source is ambiguous without more context (a gender-neutral pronoun, or a word with two senses that both fit) or you are unsure about the language.
Ignore small differences in punctuation or spelling variants. Be brief: at most 5 short items in each list (at most 12 words each, quote at most a few words of a candidate) and a rationale under 50 words."""

# Compact form for the small open-weights council judges: fixed instructions first (so the server can
# reuse its prompt cache), then the item; the answer is only the verdict, a context flag and one sentence.
_COMPACT_HEAD = """You compare two anonymous {tgt} translations (A and B) of the same {src} source. The order carries no information. Judge meaning first: who does what to whom, names (a personal name must stay a name), numbers, dates, negation and modality; fluency second.
Answer "A" if A conveys the source meaning clearly better, "B" if B does, "tie" if they are equally good or equally flawed, and "review" if you cannot decide responsibly (for example the source is ambiguous without more context).
Return JSON only."""

_COMPACT_ITEM = """Source ({src}): {source}
A ({tgt}): {a}
B ({tgt}): {b}{reference_block}"""

_REFERENCE = """
Reference translation by a professional translator ({tgt}). It is usually right but may itself contain errors. If it disagrees with the source in meaning, trust the source and set reference_conflict to true:
<reference>
{reference}
</reference>
"""


def compact_schema(with_reference: bool) -> dict:
    props = {"verdict": {"type": "string", "enum": VERDICTS}, "needs_more_context": {"type": "boolean"},
             "rationale": {"type": "string"}}
    if with_reference:
        props["reference_conflict"] = {"type": "boolean"}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def schema(with_reference: bool) -> dict:
    props = {
        "participants": {"type": "array", "items": {"type": "string"}},
        "actions": {"type": "array", "items": {"type": "string"}},
        "details": {"type": "array", "items": {"type": "string"}},
        "errors_a": {"type": "array", "items": {"type": "string"}},
        "errors_b": {"type": "array", "items": {"type": "string"}},
        "needs_more_context": {"type": "boolean"},
        "verdict": {"type": "string", "enum": VERDICTS},
        "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
        "rationale": {"type": "string"},
    }
    if with_reference:
        props["reference_conflict"] = {"type": "boolean"}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def build(src_name: str, tgt_name: str, source: str, a: str, b: str, reference: str | None = None,
          compact: bool = False) -> tuple[str, str]:
    """Return (system, user) messages. `reference=None` gives rounds 1 and 2 (blind)."""
    if compact:
        ref = (f"\nReference ({tgt_name}, may itself contain errors; set reference_conflict if it contradicts "
               f"the source): {reference}") if reference is not None else ""
        return (_COMPACT_HEAD.format(src=src_name, tgt=tgt_name),
                _COMPACT_ITEM.format(src=src_name, tgt=tgt_name, source=source, a=a or "(empty)", b=b or "(empty)",
                                     reference_block=ref))
    ref_block = _REFERENCE.format(tgt=tgt_name, reference=reference) if reference is not None else ""
    user = _BLIND.format(src=src_name, tgt=tgt_name, source=source, a=a or "(empty)", b=b or "(empty)",
                         reference_block=ref_block)
    return SYSTEM.format(src=src_name, tgt=tgt_name), user


def jev_question(src_name: str, tgt_name: str) -> tuple[str, dict]:
    """Instructions and criteria for Jev's typed Choice question (A, B, tie, review)."""
    instructions = (f"Two candidate {tgt_name} translations of the same {src_name} source are given. "
                    "Which candidate conveys the meaning of the source better? Check participants, who does "
                    "what to whom, numbers, dates, names (a personal name must stay a name), negation and "
                    "modality before fluency.")
    criteria = {
        "A": "Candidate A preserves the source meaning clearly better than candidate B.",
        "B": "Candidate B preserves the source meaning clearly better than candidate A.",
        "tie": "Both candidates preserve the meaning equally well or are equally flawed.",
        "review": "The source is ambiguous without more context, or the difference cannot be judged reliably; a human must check.",
    }
    return instructions, criteria


def jev_state(src_name: str, tgt_name: str, source: str, a: str, b: str, reference: str | None = None) -> dict:
    state = {"source_language": src_name, "target_language": tgt_name, "source": source,
             "candidate_A": a or "(empty)", "candidate_B": b or "(empty)"}
    if reference is not None:
        state["reference_translation"] = reference
        state["note"] = "The reference is usually right but may itself contain errors."
    return state
