"""Latin signa abbreviations used on Indonesian prescriptions.

Keys are normalized tokens (lowercase, dots removed). Each entry maps to the
schema field it sets and the value it sets it to.
"""
from __future__ import annotations

# "dd" = de die (per day). "3 dd 1" means 3 times a day, 1 unit each.
FREQ_WORDS = {
    "sdd": 1, "semel": 1, "qd": 1,
    "bdd": 2, "bid": 2, "bis": 2,
    "tdd": 3, "tid": 3, "ter": 3,
    "qdd": 4, "qid": 4, "quater": 4,
}

UNIT_WORDS = {
    "tab": "tablet", "tabl": "tablet", "tablet": "tablet", "tabs": "tablet",
    "caps": "capsule", "cap": "capsule", "kaps": "capsule", "kapsul": "capsule",
    "gtt": "drop", "gt": "drop", "guttae": "drop", "tetes": "drop",
    "cth": "teaspoon", "cthe": "teaspoon", "cth.": "teaspoon",
    "c": "tablespoon", "cs": "tablespoon",
    "cp": "dessertspoon",
    "ml": "ml",
    "pulv": "sachet", "pulvis": "sachet", "bks": "sachet", "sach": "sachet",
    "supp": "suppository",
    "puff": "puff",
}

TIMING_WORDS = {
    "ac": "before_meal",
    "pc": "after_meal",
    "dc": "with_meal",
    "hs": "bedtime",
    "om": "morning",
    "on": "night",
}

AS_NEEDED_WORDS = {"prn", "sns"}  # pro re nata, si necesse sit

TIMING_WORDS.update({"pagi": "morning", "malam": "night"})

# Two-token Indonesian phrases: (field, value).
PHRASES = {
    ("sebelum", "makan"): ("timing", "before_meal"),
    ("sesudah", "makan"): ("timing", "after_meal"),
    ("setelah", "makan"): ("timing", "after_meal"),
    ("saat", "makan"): ("timing", "with_meal"),
    ("sebelum", "tidur"): ("timing", "bedtime"),
    ("jika", "perlu"): ("as_needed", True),
    ("bila", "perlu"): ("as_needed", True),
    ("kalau", "perlu"): ("as_needed", True),
    ("mata", "kanan"): ("site", "right_eye"),
    ("mata", "kiri"): ("site", "left_eye"),
    ("kedua", "mata"): ("site", "both_eyes"),
    ("telinga", "kanan"): ("site", "right_ear"),
    ("telinga", "kiri"): ("site", "left_ear"),
    ("kedua", "telinga"): ("site", "both_ears"),
    ("obat", "luar"): ("route", "topical"),
}

UNIT_PHRASES = {
    ("sendok", "teh"): "teaspoon",
    ("sendok", "makan"): "tablespoon",
}

# Dosage form printed on the label: (default unit, default route).
# Used only when the signa itself does not state the unit or route.
FORMS = {
    "tablet": ("tablet", "oral"),
    "capsule": ("capsule", "oral"),
    "syrup": (None, "oral"),
    "powder": ("sachet", "oral"),
    "eye_drops": ("drop", "ophthalmic"),
    "ear_drops": ("drop", "otic"),
    "ointment": (None, "topical"),
    "cream": (None, "topical"),
    "suppository": ("suppository", "rectal"),
    "inhaler": ("puff", "inhalation"),
}

SITE_WORDS = {
    "ods": "both_eyes", "ou": "both_eyes",
    "os": "left_eye",
    "ad": "right_ear", "as": "left_ear", "au": "both_ears",
}

# Route implied by a site or stated directly.
ROUTE_WORDS = {
    "ue": "topical", "uext": "topical", "adusext": "topical", "usext": "topical",
    "po": "oral",
    "pr": "rectal",
    "inh": "inhalation",
}

SITE_ROUTE = {
    "right_eye": "ophthalmic", "left_eye": "ophthalmic", "both_eyes": "ophthalmic",
    "right_ear": "otic", "left_ear": "otic", "both_ears": "otic",
}

UNIT_ROUTE = {
    "tablet": "oral", "capsule": "oral", "teaspoon": "oral", "tablespoon": "oral",
    "dessertspoon": "oral", "sachet": "oral", "suppository": "rectal",
    "puff": "inhalation",
}

INDICATION_WORDS = {
    "febr": "fever", "febris": "fever", "demam": "fever",
    "dolor": "pain", "nyeri": "pain",
    "cephalgia": "headache", "pusing": "dizziness",
    "tussis": "cough", "batuk": "cough",
    "mual": "nausea", "nausea": "nausea",
}

# Tokens with more than one plausible reading. A rule parse that relies on
# one of these is never auto-accepted.
#   "od": "omni die" (once daily) vs "oculus dexter" (right eye)
#   "os": "oculus sinister" (left eye) vs "os" (mouth, i.e. oral)
#   "ad": "auris dextra" (right ear) vs "ad" (up to)
#   "c":  "cochlear" (tablespoon) vs "cum" (with)
AMBIGUOUS = {"od", "os", "ad", "c"}

# Tokens that carry no dosing information.
IGNORABLE = {"s", "signa", "sig", "da", "dd", "de", "die", "u", "x", "kali",
             "sehari", "hari", "dan", "et", "si", "dalam", "jam"}

# Roman numerals are only read as a dose next to a unit or right after
# "dd". "x" (times) and "s" (signa) are deliberately excluded.
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6,
         "vii": 7, "viii": 8, "ix": 9, "ss": 0.5}

FRACTIONS = {"½": 0.5, "1/2": 0.5, "¼": 0.25, "1/4": 0.25,
             "1½": 1.5, "1 1/2": 1.5, "¾": 0.75, "3/4": 0.75}
