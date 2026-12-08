"""Medical-safety metrics on top of plain WER.

* critical tokens: numbers with units, dosages, percentages, dates - the
  values a clinician cannot afford to lose;
* term recall: glossary terms present in the reference must survive;
* negation mismatch: a negated finding must not turn into a positive one.
"""
from __future__ import annotations

import re

from .normalize import normalize

_NUM_UNIT = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:%|мм|см|мг|мл|г|кг|уд/мин|ударов|ед|ме|мме/л|ммоль/л|мкг|нг/мл|мл/мин|недел[ьяи]?|нед|лет|год[а]?|мес(?:яц(?:ев|а)?)?)",
    flags=re.IGNORECASE,
)
_BARE_NUM = re.compile(r"\b\d+(?:[.,]\d+)?\b")
_NEG = re.compile(r"\b(не|нет|без|отсутствует|отсутствуют|отрицательно|не выявлено|не определяется)\b", flags=re.IGNORECASE)


def extract_critical(text: str) -> list[str]:
    t = normalize(text)
    found = [m.group(0).replace(" ", "") for m in _NUM_UNIT.finditer(t)]
    if not found:
        found = _BARE_NUM.findall(t)
    return found


def _negations(text: str, window: int = 3) -> set[str]:
    """Negated term heads, e.g. 'не повышена' -> 'повышена'."""
    words = normalize(text).split()
    out = set()
    for i, w in enumerate(words):
        if _NEG.fullmatch(w) and i + 1 < len(words):
            out.add(words[i + 1])
    return out


def _match_rate(ref_items: list[str], hyp_items: list[str]) -> tuple[float | None, float | None]:
    if not ref_items:
        return None, None
    hyp = set(hyp_items)
    hits = sum(1 for x in ref_items if x in hyp)
    recall = hits / len(ref_items)
    precision = hits / len(hyp) if hyp else 0.0
    return recall, precision


def term_recall(ref: str, hyp: str, glossary: list[list[str]]) -> float | None:
    """Share of reference glossary terms that survive in the hypothesis.

    Each glossary entry is a list of surface forms (inflections/synonyms).
    """
    if not glossary:
        return None
    r, h = normalize(ref), normalize(hyp)
    present = [entry for entry in glossary if any(normalize(form) in r for form in entry)]
    if not present:
        return None
    kept = [entry for entry in present if any(normalize(form) in h for form in entry)]
    return len(kept) / len(present)


def medical_metrics(ref: str, hyp: str, glossary: list[list[str]] | None = None) -> dict[str, float | None]:
    crit_r = extract_critical(ref)
    crit_h = extract_critical(hyp)
    crit_recall, crit_precision = _match_rate(crit_r, crit_h)
    ref_neg = _negations(ref)
    hyp_neg = _negations(hyp)
    return {
        "critical_recall": crit_recall,
        "critical_precision": crit_precision,
        "negation_missing": float(len(ref_neg - hyp_neg)) if ref_neg else 0.0,
        "negation_extra": float(len(hyp_neg - ref_neg)) if ref_neg or hyp_neg else 0.0,
        "term_recall": term_recall(ref, hyp, glossary or []),
    }
