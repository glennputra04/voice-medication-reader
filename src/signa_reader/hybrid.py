"""Hybrid rule + LLM parser.

1. Rule parse. If it is complete and unambiguous, accept it.
2. If the rule parser found a contradiction or out-of-range value, fall back.
3. Otherwise ask the LLM. Accept only if:
   - the LLM output passes strict schema validation and its confidence threshold,
   - it agrees with every field the rule parser set,
   - every field it adds is grounded in a substring of the input
     (or is the route/unit implied by the unit, site or label form),
   - the merged result has all required fields and passes range checks.
4. Anything else falls back: nothing is spoken except the fallback message.
"""
from __future__ import annotations

from dataclasses import fields
from typing import Optional

from . import lexicon as L
from .checks import missing_required, range_errors, same_value
from .llm import LLMClient, parse_llm
from .normalize import normalize
from .rules import parse_rules
from .schema import Dosing, ParseResult


def _fallback(rule: ParseResult, reasons: list[str]) -> ParseResult:
    return ParseResult(
        dosing=rule.dosing, confidence=0.0, source="fallback", accepted=False,
        normalized=rule.normalized, unknown_tokens=rule.unknown_tokens,
        missing=rule.missing, errors=rule.errors,
        warnings=rule.warnings + reasons, evidence=rule.evidence,
    )


def _grounded(evidence: str, tokens: list[str]) -> bool:
    ev = normalize(evidence)
    if not ev:
        return False
    return any(tokens[i:i + len(ev)] == ev for i in range(len(tokens) - len(ev) + 1))


def _implied(name: str, d: Dosing, form: Optional[str]) -> bool:
    form_unit, form_route = L.FORMS.get(form, (None, None)) if form else (None, None)
    if name == "route":
        implied = L.SITE_ROUTE.get(d.site) or L.UNIT_ROUTE.get(d.dose_unit) or form_route
        return implied is not None and d.route == implied
    if name == "dose_unit":
        return form_unit is not None and d.dose_unit == form_unit
    return False


def parse(text: str, llm: Optional[LLMClient] = None, form: Optional[str] = None,
          llm_threshold: float = 0.8) -> ParseResult:
    rule = parse_rules(text, form)
    if rule.accepted:
        return rule
    if rule.errors:
        return _fallback(rule, ["rule parser found contradictory or out-of-range values"])
    if llm is None:
        return _fallback(rule, ["rule parse incomplete and no LLM configured"])

    lr = parse_llm(text, llm, form, threshold=llm_threshold)
    if lr.errors:
        return _fallback(rule, [f"LLM: {e}" for e in lr.errors])

    reasons: list[str] = []
    if lr.confidence < llm_threshold:
        reasons.append(f"LLM confidence {lr.confidence:.2f} below {llm_threshold}")

    rd, ld = rule.dosing, lr.dosing
    for name in rule.evidence:
        rv, lv = getattr(rd, name), getattr(ld, name)
        if (name == "as_needed" or lv is not None) and not same_value(rv, lv):
            reasons.append(f"rule and LLM disagree on {name}: {rv!r} vs {lv!r}")

    values = rd.to_dict()
    evidence = dict(rule.evidence)
    tokens = rule.normalized.split()
    ungrounded: list[tuple[str, str]] = []
    for f in fields(Dosing):
        name = f.name
        if name in rule.evidence:
            continue
        lv = getattr(ld, name)
        if lv is None or (name == "as_needed" and lv is False):
            continue
        values[name] = lv
        ev = lr.evidence.get(name, "")
        if _grounded(ev, tokens):
            evidence[name] = f"llm:{ev}"
        else:
            ungrounded.append((name, ev))

    merged = Dosing.from_dict(values)
    for name, ev in ungrounded:
        if _implied(name, merged, form):
            evidence[name] = "llm:implied"
        else:
            reasons.append(f"LLM value for {name} not found in the text (evidence {ev!r})")

    missing = missing_required(merged)
    if missing:
        reasons.append(f"still missing: {', '.join(missing)}")
    reasons.extend(range_errors(merged))
    if reasons:
        return _fallback(rule, reasons)

    return ParseResult(
        dosing=merged, confidence=round(lr.confidence, 2), source="hybrid", accepted=True,
        normalized=rule.normalized, unknown_tokens=rule.unknown_tokens,
        warnings=rule.warnings, evidence=evidence,
    )
