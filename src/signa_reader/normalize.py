"""Turn a raw signa line into a list of normalized tokens."""
from __future__ import annotations

import re
import string
import unicodedata

from .lexicon import FREQ_WORDS

_FRACTION_CHARS = {"½": " 1/2 ", "¼": " 1/4 ", "¾": " 3/4 "}
# Runs of single letters separated by dots: "t.d.d." -> "tdd", "p.c" -> "pc".
_DOTTED_ABBR = re.compile(r"(?<![a-z])((?:[a-z]\.)+[a-z]?)(?![a-z])")
_AD_US_EXT = re.compile(r"\bad\s*us(?:um)?\s*ext(?:ernum)?\b")
_TOKEN = re.compile(r"\d+(?:\.\d+)?(?:/\d+)?|[a-z]+|\S")


def normalize(text: str) -> list[str]:
    s = text
    for ch, rep in _FRACTION_CHARS.items():
        s = s.replace(ch, rep)
    s = unicodedata.normalize("NFKC", s).lower()
    s = re.sub(r"(?<=\d),(?=\d)", ".", s)          # Indonesian decimal comma
    s = _DOTTED_ABBR.sub(lambda m: m.group(1).replace(".", ""), s)
    s = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", s)       # remaining dots, except decimals
    s = re.sub(r"(\d)\s*/\s*(\d)", r"\1/\2", s)
    s = _AD_US_EXT.sub(" usext ", s)

    tokens: list[str] = []
    for tok in _TOKEN.findall(s):
        if tok in string.punctuation:
            continue
        # "S.t.d.d." collapses to "stdd": split off the leading signa "s".
        if tok.startswith("s") and tok not in FREQ_WORDS and tok[1:] in FREQ_WORDS:
            tokens.extend(["s", tok[1:]])
            continue
        tokens.append(tok)
    return tokens


def normalize_text(text: str) -> str:
    return " ".join(normalize(text))
