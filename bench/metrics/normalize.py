"""Russian text normalization shared by WER and medical metrics.

Rules are conservative: we never drop digits or units, because they carry
clinical meaning. The raw transcript is always stored next to the metrics.
"""
from __future__ import annotations

import re
import unicodedata

_QUOTES = re.compile(r"[«»\"“”„']")
_DASHES = re.compile(r"[–—−]")
_DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")
_SPACES = re.compile(r"\s+")
_PUNCT = re.compile(r"[^\w\s.%/-]", flags=re.UNICODE)
# a dot is kept only between digits (decimal separator)
_LONE_DOT = re.compile(r"(?<!\d)\.|\.(?!\d)")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.lower().replace("ё", "е")
    text = _QUOTES.sub(" ", text)
    text = _DASHES.sub("-", text)
    text = re.sub(r"(?<!\w)-|-(?!\w)", " ", text)
    text = _DECIMAL_COMMA.sub(".", text)
    text = text.replace(",", " ")
    text = _LONE_DOT.sub(" ", text)
    text = _PUNCT.sub(" ", text)
    text = _SPACES.sub(" ", text).strip()
    return text


def tokens(text: str) -> list[str]:
    return normalize(text).split()
