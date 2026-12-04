"""Structured dosing schema.

Field layout is inspired by the ParseRx sig schema (Apache-2.0, (c) 2023 CodeRx, LLC).
No ParseRx code is vendored here; see NOTICE.md before copying any of it.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any, Optional

# Canonical value sets. Parsers (rule and LLM) may only emit these values.
UNITS = (
    "tablet", "capsule", "drop", "teaspoon", "tablespoon",
    "dessertspoon", "ml", "sachet", "suppository", "puff",
)
ROUTES = ("oral", "topical", "ophthalmic", "otic", "rectal", "inhalation")
SITES = ("right_eye", "left_eye", "both_eyes", "right_ear", "left_ear", "both_ears")
TIMINGS = ("before_meal", "after_meal", "with_meal", "bedtime", "morning", "night")
INDICATIONS = ("fever", "pain", "headache", "dizziness", "cough", "nausea")

# A wrong value in any of these fields can cause a dosing error.
CRITICAL_FIELDS = (
    "dose", "dose_unit", "frequency_per_day", "interval_hours",
    "as_needed", "route", "site",
)


@dataclass
class Dosing:
    dose: Optional[float] = None            # amount per administration (1, 0.5, 2 ...)
    dose_unit: Optional[str] = None         # one of UNITS
    frequency_per_day: Optional[int] = None
    interval_hours: Optional[int] = None
    as_needed: bool = False
    route: Optional[str] = None             # one of ROUTES
    site: Optional[str] = None              # one of SITES
    timing: Optional[str] = None            # one of TIMINGS
    duration_days: Optional[int] = None
    indication: Optional[str] = None        # one of INDICATIONS

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Dosing":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})


@dataclass
class ParseResult:
    dosing: Dosing
    confidence: float
    source: str                              # "rule", "llm", "hybrid", "fallback"
    accepted: bool = False                   # True only if safe to speak and schedule
    normalized: str = ""
    unknown_tokens: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)     # hard failures: contradictions, out of range
    warnings: list[str] = field(default_factory=list)   # soft issues: ambiguity, inference notes
    evidence: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["dosing"] = self.dosing.to_dict()
        return d
