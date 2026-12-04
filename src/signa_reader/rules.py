"""Deterministic parser for Latin and Indonesian signa.

The rule parser only auto-accepts a parse when every token was understood,
nothing was ambiguous, nothing contradicted, and all required fields are set.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from . import lexicon as L
from .checks import missing_required, range_errors, same_value
from .normalize import normalize
from .schema import Dosing, ParseResult

FREQ_MARKERS = {"dd", "x", "kali"}
DAY_WORDS = {"hari", "days", "day"}
HOUR_WORDS = {"h", "jam", "hours", "hour"}
INTERVAL_WORDS = {"q", "tiap", "setiap", "every"}
DURATION_WORDS = {"selama", "for"}
CONNECTIVES = {"bila", "jika", "kalau", "saat"}


@dataclass
class _State:
    values: dict[str, Any] = field(default_factory=dict)
    evidence: dict[str, str] = field(default_factory=dict)
    unknown: list[str] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)

    def set(self, name: str, value: Any, evidence: str) -> None:
        if name in self.values:
            if not same_value(self.values[name], value):
                self.conflicts.append(
                    f"{name}: {self.values[name]!r} ('{self.evidence[name]}') "
                    f"vs {value!r} ('{evidence}')")
            return
        self.values[name] = value
        self.evidence[name] = evidence


def _number(tok: str) -> Optional[float]:
    if re.fullmatch(r"\d+(?:\.\d+)?", tok):
        return float(tok)
    m = re.fullmatch(r"(\d+)/(\d+)", tok)
    if m and int(m.group(2)) != 0:
        return int(m.group(1)) / int(m.group(2))
    return None


def _read_number(tokens: list[str], i: int, allow_roman: bool) -> tuple[Optional[float], int]:
    if i >= len(tokens):
        return None, 0
    v = _number(tokens[i])
    if v is not None:
        # "1 1/2" -> 1.5
        if v.is_integer() and "/" not in tokens[i] and i + 1 < len(tokens) and "/" in tokens[i + 1]:
            f = _number(tokens[i + 1])
            if f is not None and f < 1:
                return v + f, 2
        return v, 1
    if allow_roman and tokens[i] in L.ROMAN:
        return float(L.ROMAN[tokens[i]]), 1
    return None, 0


def _read_unit(tokens: list[str], i: int) -> tuple[Optional[str], int]:
    if i + 1 < len(tokens) and (tokens[i], tokens[i + 1]) in L.UNIT_PHRASES:
        return L.UNIT_PHRASES[(tokens[i], tokens[i + 1])], 2
    if i < len(tokens) and tokens[i] in L.UNIT_WORDS and tokens[i] not in L.AMBIGUOUS:
        return L.UNIT_WORDS[tokens[i]], 1
    return None, 0


def _as_int(x: float) -> Any:
    return int(x) if float(x).is_integer() else x


def parse_rules(text: str, form: Optional[str] = None) -> ParseResult:
    tokens = normalize(text)
    st = _State()
    n = len(tokens)
    i = 0
    expect_dose = False

    while i < n:
        t = tokens[i]
        nxt = tokens[i + 1] if i + 1 < n else None

        if nxt is not None and (t, nxt) in L.PHRASES:
            name, value = L.PHRASES[(t, nxt)]
            st.set(name, value, f"{t} {nxt}")
            i += 2
            continue

        num, used = _read_number(tokens, i, allow_roman=expect_dose)
        if num is not None:
            j = i + used
            after = tokens[j] if j < n else None
            span = " ".join(tokens[i:j])
            if after in FREQ_MARKERS and used == 1:
                st.set("frequency_per_day", _as_int(num), f"{span} {after}")
                expect_dose = True
                i = j + 1
                continue
            if after in DAY_WORDS:
                st.set("duration_days", _as_int(num), f"{span} {after}")
                i = j + 1
                continue
            unit, ulen = _read_unit(tokens, j)
            if unit:
                ev = " ".join(tokens[i:j + ulen])
                st.set("dose", num, ev)
                st.set("dose_unit", unit, ev)
                expect_dose = False
                i = j + ulen
                continue
            if expect_dose:
                st.set("dose", num, span)
                expect_dose = False
                i = j
                continue
            st.unknown.append(span)
            i = j
            continue

        if t in INTERVAL_WORDS:
            num, used = _read_number(tokens, i + 1, allow_roman=False)
            k = i + 1 + used
            if num is not None and k < n and tokens[k] in HOUR_WORDS:
                st.set("interval_hours", _as_int(num), " ".join(tokens[i:k + 1]))
                i = k + 1
                continue

        if t in DURATION_WORDS:
            num, used = _read_number(tokens, i + 1, allow_roman=False)
            k = i + 1 + used
            if num is not None and k < n and tokens[k] in DAY_WORDS:
                st.set("duration_days", _as_int(num), " ".join(tokens[i:k + 1]))
                i = k + 1
                continue

        unit, ulen = _read_unit(tokens, i)
        if unit:
            j = i + ulen
            st.set("dose_unit", unit, " ".join(tokens[i:j]))
            num, used = _read_number(tokens, j, allow_roman=True)
            if num is not None and not (j + used < n and tokens[j + used] in FREQ_MARKERS):
                st.set("dose", num, " ".join(tokens[i:j + used]))
                expect_dose = False
                i = j + used
            else:
                i = j
            continue

        if t in L.AMBIGUOUS:
            st.ambiguous.append(t)
        elif t in L.FREQ_WORDS:
            st.set("frequency_per_day", L.FREQ_WORDS[t], t)
            expect_dose = True
        elif t in L.TIMING_WORDS:
            st.set("timing", L.TIMING_WORDS[t], t)
        elif t in L.AS_NEEDED_WORDS:
            st.set("as_needed", True, t)
        elif t in L.SITE_WORDS:
            st.set("site", L.SITE_WORDS[t], t)
        elif t in L.ROUTE_WORDS:
            st.set("route", L.ROUTE_WORDS[t], t)
        elif t in L.INDICATION_WORDS:
            st.set("indication", L.INDICATION_WORDS[t], t)
        elif t in CONNECTIVES and nxt in L.INDICATION_WORDS:
            st.set("as_needed", True, f"{t} {nxt}")   # "bila demam" = when feverish
        elif t not in L.IGNORABLE:
            st.unknown.append(t)
        i += 1

    warnings: list[str] = []
    form_unit, form_route = L.FORMS.get(form, (None, None)) if form else (None, None)
    if form and form not in L.FORMS:
        warnings.append(f"unknown label form {form!r} ignored")

    if "dose_unit" not in st.values and form_unit:
        st.set("dose_unit", form_unit, f"inferred:label form {form}")

    # Resolve ambiguous tokens from context, but never auto-accept them.
    for tok in sorted(set(st.ambiguous), key=lambda x: x != "c"):
        unit = st.values.get("dose_unit")
        if tok == "c" and unit is None:
            st.set("dose_unit", "tablespoon", "c (cochlear)")
        elif tok == "od":
            if unit == "drop":
                st.set("site", "right_eye", "od (oculus dexter)")
            else:
                st.set("frequency_per_day", 1, "od (omni die)")
        elif tok == "os" and unit == "drop":
            st.set("site", "left_eye", "os (oculus sinister)")
        elif tok == "ad" and unit == "drop":
            st.set("site", "right_ear", "ad (auris dextra)")
        warnings.append(f"ambiguous token '{tok}' needs confirmation")

    if "route" not in st.values:
        site, unit = st.values.get("site"), st.values.get("dose_unit")
        if site in L.SITE_ROUTE:
            st.set("route", L.SITE_ROUTE[site], f"inferred:site {site}")
        elif unit in L.UNIT_ROUTE:
            st.set("route", L.UNIT_ROUTE[unit], f"inferred:unit {unit}")
        elif form_route:
            st.set("route", form_route, f"inferred:label form {form}")

    dosing = Dosing.from_dict(st.values)
    missing = missing_required(dosing)
    errors = st.conflicts + range_errors(dosing)

    if errors:
        confidence = 0.0
    else:
        confidence = max(0.0, 1.0 - 0.25 * len(st.unknown)
                         - 0.3 * len(set(st.ambiguous)) - 0.5 * len(missing))
    accepted = not (st.unknown or st.ambiguous or missing or errors)

    return ParseResult(
        dosing=dosing,
        confidence=round(confidence, 2),
        source="rule",
        accepted=accepted,
        normalized=" ".join(tokens),
        unknown_tokens=st.unknown,
        missing=missing,
        errors=errors,
        warnings=warnings,
        evidence=st.evidence,
    )
