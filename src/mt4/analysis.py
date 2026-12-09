"""Automatic error analysis (no LLM): the failure types the professor listed.

* wrong output language / script   - QwenMT copied the Turkish source into "Dutch" (lecture, 01:39)
* copied source                     - same case, measured by similarity to the source
* repetition loop                   - a Transformer that never emits the end token keeps repeating (00:29)
* too short / too long              - omissions and hallucinated additions
* numbers not preserved             - amounts, dates and times (Turkish uses 1.250,50 and 09.30)
* English left in the output        - a pivot-specific leak
* challenge checks                  - per-item facts: names kept as names, idioms not translated
                                      literally, the right word sense, negation and modality kept
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache

# --------------------------------------------------------------------------- normalisation

_AR_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_AR_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_TR_MAP = str.maketrans({"â": "a", "î": "i", "û": "u", "Â": "a", "Î": "i", "Û": "u"})
_PROCLITICS = ("وبال", "وكال", "فبال", "وال", "فال", "بال", "كال", "ولل", "لل", "ال", "و", "ف", "ب", "ك", "ل", "س")


def norm_ar(text: str) -> str:
    text = _AR_DIACRITICS.sub("", text).translate(_AR_MAP).translate(_DIGITS)
    return text.lower()


def norm_tr(text: str) -> str:
    text = text.replace("I", "ı").replace("İ", "i").translate(_TR_MAP)
    return text.lower()


def normalise(text: str, lang: str) -> str:
    return norm_ar(text) if lang.startswith("arb") or lang == "ar" else norm_tr(text)


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text)


def _variants(tok: str, arabic: bool) -> list[str]:
    out = [tok]
    if arabic:
        for p in _PROCLITICS:
            if tok.startswith(p) and len(tok) - len(p) >= 2:
                out.append(tok[len(p):])
    return out


def contains(text: str, phrase: str, lang: str) -> bool:
    """Morphology-aware phrase match: multi-word -> substring; "-suffix" -> inside a word (Turkish
    -ebilir in gecikebilir); one word -> token prefix match after stripping Arabic proclitics such as
    و/ب/ال; very short words need an exact token."""
    arabic = lang.startswith("arb") or lang == "ar"
    t, p = normalise(text, lang), normalise(phrase, lang)
    if p.startswith("-"):
        return any(p[1:] in tok for tok in tokens(t))
    if " " in p.strip():
        return p.strip() in " ".join(tokens(t))
    for tok in tokens(t):
        for v in _variants(tok, arabic):
            if v == p or (len(p) >= 3 and v.startswith(p)):
                return True
    return False


# --------------------------------------------------------------------------- scripts and language

def script_share(text: str, script: str) -> float:
    """Share of letters written in `script` ('Arab' or 'Latn')."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    key = "ARABIC" if script == "Arab" else "LATIN"
    return sum(key in unicodedata.name(c, "") for c in letters) / len(letters)


@lru_cache(maxsize=1)
def _detector():
    try:
        from lingua import Language, LanguageDetectorBuilder
    except ImportError:
        return None
    langs = [Language.TURKISH, Language.ARABIC, Language.ENGLISH, Language.AZERBAIJANI,
             Language.PERSIAN, Language.URDU, Language.GERMAN, Language.FRENCH]
    return LanguageDetectorBuilder.from_languages(*langs).build()


_ISO = {"tur_Latn": "TURKISH", "arb_Arab": "ARABIC", "eng_Latn": "ENGLISH"}


def detected_language(text: str) -> str | None:
    det = _detector()
    if det is None or not text.strip():
        return None
    lang = det.detect_language_of(text)
    return lang.name if lang else None


def wrong_language(text: str, tgt: str, min_words: int = 5) -> bool:
    """Language-ID check; skipped for very short segments, where detectors are unreliable."""
    if len(tokens(text)) < min_words:
        return False
    got = detected_language(text)
    return got is not None and got != _ISO.get(tgt, got)


# --------------------------------------------------------------------------- loops, copies, length

def max_repeat(text: str, max_n: int = 4) -> int:
    """Longest run of an immediately repeated token n-gram (n <= max_n)."""
    toks = tokens(text.lower())
    best = 1
    for n in range(1, max_n + 1):
        i = 0
        while i + 2 * n <= len(toks):
            reps = 1
            while i + (reps + 1) * n <= len(toks) and toks[i + reps * n:i + (reps + 1) * n] == toks[i:i + n]:
                reps += 1
            best = max(best, reps if n > 1 or reps >= 3 else 1)
            i += 1
    return best


def has_loop(text: str) -> bool:
    return max_repeat(text) >= 3


def copy_ratio(hyp: str, src: str) -> float:
    return SequenceMatcher(None, hyp.lower(), src.lower()).ratio() if hyp and src else 0.0


def length_ratio(hyp: str, ref: str) -> float:
    return len(hyp) / max(len(ref), 1)


# --------------------------------------------------------------------------- numbers

_RAW_NUM_WORDS = {
    # Turkish
    "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10,
    "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90,
    "yüz": 100, "bin": 1000,
    # Arabic (normalised spelling: ة->ه, أ->ا)
    "واحد": 1, "واحده": 1, "اثنان": 2, "اثنين": 2, "اثنتين": 2, "اثنتان": 2, "ثلاث": 3, "ثلاثه": 3,
    "اربع": 4, "اربعه": 4, "خمس": 5, "خمسه": 5, "ست": 6, "سته": 6, "سبع": 7, "سبعه": 7, "ثمان": 8,
    "ثماني": 8, "ثمانيه": 8, "تسع": 9, "تسعه": 9, "عشر": 10, "عشره": 10, "عشرون": 20, "عشرين": 20,
    "ثلاثون": 30, "ثلاثين": 30, "اربعون": 40, "اربعين": 40, "خمسون": 50, "خمسين": 50, "ستون": 60,
    "ستين": 60, "سبعون": 70, "سبعين": 70, "ثمانون": 80, "ثمانين": 80, "تسعون": 90, "تسعين": 90,
    "مئه": 100, "مائه": 100, "الف": 1000,
    # English (pivot side)
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "twenty": 20, "fifty": 50, "hundred": 100, "thousand": 1000,
}
_NUM_WORDS = {norm_ar(k): v for k, v in _RAW_NUM_WORDS.items()}   # same normalisation as the text
_DUAL_HINTS = ("عامين", "سنتين", "ساعتين", "يومين", "شهرين", "لوحتين", "كتابين", "عامان", "سنتان")


def _parse_number(tok: str) -> set[float]:
    vals: set[float] = set()
    if re.fullmatch(r"\d{1,2}[.:]\d{2}", tok):              # a time such as 09.30 / 17:00
        h, m = re.split(r"[.:]", tok)
        vals |= {float(int(h)), float(int(m))}
    if ":" in tok:                                           # times, ratios, scores (2:1, 10:30:15)
        vals |= {float(int(p)) for p in tok.split(":") if p.isdigit()}
        return vals
    if "." in tok and "," in tok:                            # both separators: the last one is decimal
        dec = "," if tok.rfind(",") > tok.rfind(".") else "."
        th = "." if dec == "," else ","
        try:
            vals.add(float(tok.replace(th, "").replace(dec, ".")))
        except ValueError:
            pass
        return vals
    for sep in (".", ","):
        if sep in tok:
            parts = tok.split(sep)
            if len(parts) > 2:                               # 1.000.000
                vals.add(float("".join(parts)))
            elif len(parts[1]) == 3:                         # 1.250 -> 1250 or 1.25
                vals |= {float("".join(parts)), float(f"{parts[0]}.{parts[1]}")}
            else:                                            # 7,8 -> 7.8
                vals.add(float(f"{parts[0]}.{parts[1]}"))
            return vals
    vals.add(float(tok))
    return vals


def extract_numbers(text: str, with_words: bool = True) -> set[float]:
    t = text.translate(_DIGITS).replace("٫", ".").replace("٬", ",").replace("٪", "%")
    vals: set[float] = set()
    for tok in re.findall(r"\d+(?:[.,:]\d+)*", t):
        tok = tok.strip(".,:")
        if tok:
            vals |= _parse_number(tok)
    if with_words:
        for w in tokens(norm_ar(norm_tr(t))):
            for v in _variants(w, True):
                if v in _NUM_WORDS:
                    vals.add(float(_NUM_WORDS[v]))
        if any(norm_ar(h) in norm_ar(t) for h in _DUAL_HINTS):
            vals.add(2.0)
    return vals


def numbers_preserved(src: str, hyp: str) -> tuple[int, int]:
    """(found, expected): digit-written numbers of the source that reappear in the output."""
    want = extract_numbers(src, with_words=False)
    if not want:
        return 0, 0
    got = extract_numbers(hyp)
    # a source token may have several readings (1.250 = 1250 or 1.25); count it once
    groups = []
    for tok in re.findall(r"\d+(?:[.,:]\d+)*", src.translate(_DIGITS).replace("٫", ".").replace("٬", ",")):
        tok = tok.strip(".,:")
        if tok:
            groups.append(_parse_number(tok))
    found = sum(1 for g in groups if any(abs(v - w) < 1e-6 for v in g for w in got))
    return found, len(groups)


# --------------------------------------------------------------------------- per-segment flags

def segment_flags(src: str, hyp: str, ref: str, tgt: str, tgt_script: str) -> dict:
    found, expected = numbers_preserved(src, hyp)
    lr = length_ratio(hyp, ref)
    return {
        "empty": not hyp.strip(),
        "wrong_script": script_share(hyp, tgt_script) < 0.5 if hyp.strip() else False,
        "wrong_language": wrong_language(hyp, tgt) if hyp.strip() else False,
        "copied_source": copy_ratio(hyp, src) > 0.7 and len(src) > 8,
        "loop": has_loop(hyp),
        "too_short": lr < 0.5,
        "too_long": lr > 2.0,
        "latin_share": round(1 - script_share(hyp, "Arab"), 3) if tgt_script == "Arab" else None,
        "numbers_found": found,
        "numbers_expected": expected,
        "len_ratio": round(lr, 3),
    }


FLAG_NAMES = ["empty", "wrong_script", "wrong_language", "copied_source", "loop", "too_short", "too_long"]


def summarise_flags(flags: list[dict]) -> dict:
    n = len(flags)
    out = {f"{k}_rate": sum(f[k] for f in flags) / n if n else 0.0 for k in FLAG_NAMES}
    exp = sum(f["numbers_expected"] for f in flags)
    out["number_preservation"] = sum(f["numbers_found"] for f in flags) / exp if exp else None
    out["numbers_expected"] = exp
    lat = [f["latin_share"] for f in flags if f.get("latin_share") is not None]
    out["mean_latin_share"] = sum(lat) / len(lat) if lat else None
    out["mean_len_ratio"] = sum(f["len_ratio"] for f in flags) / n if n else None
    out["n"] = n
    return out


# --------------------------------------------------------------------------- challenge checks

def check_item(item: dict, hyp: str, tgt: str) -> dict:
    """Evaluate one challenge item. Returns pass/fail plus the reason for each failed check."""
    checks = item.get("checks", {}) or {}
    failures = []
    for group in checks.get("must_contain_any", []):
        if not any(contains(hyp, p, tgt) for p in group):
            failures.append(f"missing one of: {' | '.join(group)}")
    for bad in checks.get("must_not_contain", []):
        if contains(hyp, bad, tgt):
            failures.append(f"contains forbidden: {bad}")
    if checks.get("numbers"):
        got = extract_numbers(hyp)
        for v in checks["numbers"]:
            if not any(abs(float(v) - g) < 1e-6 for g in got):
                failures.append(f"number missing: {v}")
    if hyp.strip() and script_share(hyp, "Arab" if tgt.startswith("arb") else "Latn") < 0.5:
        failures.append("wrong script")
    return {"id": item["id"], "category": item["category"], "checked": bool(checks),
            "passed": not failures, "failures": failures}
