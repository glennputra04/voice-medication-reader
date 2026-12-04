"""Indonesian speech text built only from fixed templates and structured fields.

No free text from the LLM or the label ever reaches the speech output except the
drug name, which the caller supplies explicitly.
"""
from __future__ import annotations

from typing import Optional

from .schema import Dosing, ParseResult

FALLBACK_TEXT = ("Maaf, aturan pakai obat ini tidak dapat dibaca dengan yakin. "
                 "Mohon tanyakan langsung kepada apoteker atau dokter Anda.")

_ONES = ["nol", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan"]
_FRACTIONS = {0.5: "setengah", 0.25: "seperempat", 0.75: "tiga perempat"}

UNIT_WORDS = {
    "tablet": "tablet", "capsule": "kapsul", "drop": "tetes", "teaspoon": "sendok teh",
    "tablespoon": "sendok makan", "dessertspoon": "sendok bubur", "ml": "mililiter",
    "sachet": "bungkus", "suppository": "supositoria", "puff": "semprotan",
}
VERBS = {
    "oral": "Minum", "topical": "Oleskan", "ophthalmic": "Teteskan", "otic": "Teteskan",
    "rectal": "Masukkan", "inhalation": "Hirup",
}
SITE_WORDS = {
    "right_eye": "pada mata kanan", "left_eye": "pada mata kiri", "both_eyes": "pada kedua mata",
    "right_ear": "pada telinga kanan", "left_ear": "pada telinga kiri",
    "both_ears": "pada kedua telinga",
}
TIMING_WORDS = {
    "before_meal": "sebelum makan", "after_meal": "sesudah makan", "with_meal": "saat makan",
    "bedtime": "sebelum tidur", "morning": "pada pagi hari", "night": "pada malam hari",
}
INDICATION_WORDS = {
    "fever": "demam", "pain": "nyeri", "headache": "sakit kepala", "dizziness": "pusing",
    "cough": "batuk", "nausea": "mual",
}


def int_words(n: int) -> str:
    if n < 10:
        return _ONES[n]
    if n == 10:
        return "sepuluh"
    if n == 11:
        return "sebelas"
    if n < 20:
        return f"{_ONES[n - 10]} belas"
    if n < 100:
        tens, rest = divmod(n, 10)
        return f"{_ONES[tens]} puluh" + (f" {_ONES[rest]}" if rest else "")
    if n < 1000:
        hundreds, rest = divmod(n, 100)
        head = "seratus" if hundreds == 1 else f"{_ONES[hundreds]} ratus"
        return head + (f" {int_words(rest)}" if rest else "")
    return str(n)


def number_words(x: float) -> str:
    whole = int(x)
    frac = round(x - whole, 4)
    if frac == 0:
        return int_words(whole)
    if frac in _FRACTIONS:
        return _FRACTIONS[frac] if whole == 0 else f"{int_words(whole)} {_FRACTIONS[frac]}"
    a, b = f"{x:g}".split(".")
    return f"{int_words(int(a))} koma {' '.join(_ONES[int(c)] for c in b)}"


def dosing_text(d: Dosing) -> str:
    verb = VERBS[d.route]
    if d.dose is not None:
        head = f"{verb} {number_words(d.dose)} {UNIT_WORDS[d.dose_unit]}"
    elif d.route == "topical":
        head = "Gunakan sebagai obat luar"
    else:
        head = verb
    if d.site:
        head += f" {SITE_WORDS[d.site]}"
    elif d.route == "rectal":
        head += " melalui dubur"

    parts = [head]
    if d.as_needed:
        prn = "hanya jika perlu"
        if d.indication:
            prn += f", bila {INDICATION_WORDS[d.indication]}"
        parts.append(prn)
        if d.frequency_per_day:
            parts.append(f"paling banyak {int_words(d.frequency_per_day)} kali sehari")
        if d.interval_hours:
            parts.append(f"dengan jarak paling sedikit {int_words(d.interval_hours)} jam")
    else:
        if d.interval_hours:
            parts.append(f"setiap {int_words(d.interval_hours)} jam")
        elif d.frequency_per_day:
            parts.append(f"{int_words(d.frequency_per_day)} kali sehari")
        if d.indication:
            parts.append(f"untuk {INDICATION_WORDS[d.indication]}")
    if d.timing:
        parts.append(TIMING_WORDS[d.timing])
    if d.duration_days:
        parts.append(f"selama {int_words(d.duration_days)} hari")
    return ", ".join(parts) + "."


def render(result: ParseResult, drug_name: Optional[str] = None) -> str:
    """Speech text for a parse result. Unaccepted results only ever get FALLBACK_TEXT."""
    if not result.accepted:
        return FALLBACK_TEXT
    text = dosing_text(result.dosing)
    return f"{drug_name.strip()}. {text}" if drug_name else text
