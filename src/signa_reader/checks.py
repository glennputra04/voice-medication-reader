"""Validation shared by the rule parser, the LLM parser and the hybrid."""
from __future__ import annotations

import math
from typing import Any

from .lexicon import SITE_ROUTE
from .schema import INDICATIONS, ROUTES, SITES, TIMINGS, UNITS, Dosing


def same_value(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, abs_tol=1e-9)
    return a == b


def _is_int(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and float(x).is_integer()


def missing_required(d: Dosing) -> list[str]:
    """Fields that must be known before anything is spoken or scheduled."""
    missing = []
    topical = d.route == "topical"
    if d.route is None:
        missing.append("route")
    if d.dose is None and not topical:
        missing.append("dose")
    if d.dose_unit is None and (d.dose is not None or not topical):
        missing.append("dose_unit")
    if d.frequency_per_day is None and d.interval_hours is None and not d.as_needed:
        missing.append("frequency_per_day")
    if d.route in ("ophthalmic", "otic") and d.site is None:
        missing.append("site")
    return missing


def range_errors(d: Dosing) -> list[str]:
    errors = []
    if d.dose is not None and not (0 < d.dose <= 60):
        errors.append(f"dose {d.dose} out of range")
    if d.frequency_per_day is not None and not (_is_int(d.frequency_per_day) and 1 <= d.frequency_per_day <= 12):
        errors.append(f"frequency_per_day {d.frequency_per_day} out of range")
    if d.interval_hours is not None and not (_is_int(d.interval_hours) and 1 <= d.interval_hours <= 72):
        errors.append(f"interval_hours {d.interval_hours} out of range")
    if d.duration_days is not None and not (_is_int(d.duration_days) and 1 <= d.duration_days <= 365):
        errors.append(f"duration_days {d.duration_days} out of range")
    if (d.frequency_per_day and d.interval_hours
            and d.frequency_per_day * d.interval_hours > 24):
        errors.append(f"{d.frequency_per_day}x a day does not fit every {d.interval_hours} h")
    for name, allowed in (("dose_unit", UNITS), ("route", ROUTES), ("site", SITES),
                          ("timing", TIMINGS), ("indication", INDICATIONS)):
        v = getattr(d, name)
        if v is not None and v not in allowed:
            errors.append(f"{name} {v!r} not in schema")
    if d.site and d.route and SITE_ROUTE.get(d.site) != d.route:
        errors.append(f"site {d.site} does not match route {d.route}")
    return errors
