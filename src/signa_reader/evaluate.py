"""Evaluate rule-only, LLM-only and hybrid parsers on a gold set.

Gold file: JSONL, one object per line:
  {"id": "...", "text": "3 dd 1 tab pc", "form": null,
   "gold": {"dose": 1, "dose_unit": "tablet", ...},
   "validated_by": "apt. Name, STRA no." | null}

Critical dosing error: the system ACCEPTED a parse (so it would be spoken and
scheduled) and at least one CRITICAL_FIELDS value differs from gold.
Abstentions (fallback) are not errors; they are reported as lost coverage.
"""
from __future__ import annotations

import json
from dataclasses import fields
from pathlib import Path
from typing import Any, Callable

from .checks import same_value
from .schema import CRITICAL_FIELDS, Dosing, ParseResult

System = Callable[[str, Any], ParseResult]


def load_gold(path: str) -> list[dict[str, Any]]:
    items = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        if "text" not in item or "gold" not in item:
            raise ValueError(f"{path}:{n}: needs 'text' and 'gold'")
        item.setdefault("id", str(n))
        items.append(item)
    return items


def mismatches(pred: Dosing, gold: Dosing) -> list[str]:
    return [f.name for f in fields(Dosing)
            if not same_value(getattr(pred, f.name), getattr(gold, f.name))]


def evaluate(items: list[dict[str, Any]], systems: dict[str, System]) -> dict[str, Any]:
    report: dict[str, Any] = {
        "n": len(items),
        "validated": sum(1 for it in items if it.get("validated_by")),
        "systems": {},
    }
    for name, run in systems.items():
        accepted = critical = exact = 0
        field_ok = {f.name: 0 for f in fields(Dosing)}
        records = []
        for it in items:
            gold = Dosing.from_dict(it["gold"])
            res = run(it["text"], it.get("form"))
            bad = mismatches(res.dosing, gold)
            crit = [f for f in bad if f in CRITICAL_FIELDS]
            if res.accepted:
                accepted += 1
                exact += not bad
                critical += bool(crit)
                for f in field_ok:
                    field_ok[f] += f not in bad
            records.append({"id": it["id"], "text": it["text"], "accepted": res.accepted,
                            "source": res.source, "critical_error": res.accepted and bool(crit),
                            "mismatched": bad, "pred": res.dosing.to_dict(),
                            "warnings": res.warnings, "errors": res.errors})
        n = len(items) or 1
        report["systems"][name] = {
            "accepted": accepted,
            "coverage": accepted / n,
            "critical_errors": critical,
            "critical_error_rate": critical / n,
            "critical_error_rate_of_accepted": critical / accepted if accepted else 0.0,
            "exact_match_of_accepted": exact / accepted if accepted else 0.0,
            "field_accuracy_of_accepted": {f: v / accepted if accepted else 0.0
                                           for f, v in field_ok.items()},
            "items": records,
        }
    return report


def summary_table(report: dict[str, Any]) -> str:
    rows = ["| system | accepted | coverage | critical errors | critical error rate (of N) | of accepted |",
            "|---|---|---|---|---|---|"]
    for name, s in report["systems"].items():
        rows.append(f"| {name} | {s['accepted']}/{report['n']} | {s['coverage']:.1%} | "
                    f"{s['critical_errors']} | {s['critical_error_rate']:.1%} | "
                    f"{s['critical_error_rate_of_accepted']:.1%} |")
    return "\n".join(rows)
