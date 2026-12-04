"""Load drug names for TTS pronunciation tests.

Intended for the Pharma-safe Index Dataset (UKDW, Mendeley Data, CC BY 4.0).
The dataset is not bundled; download it yourself and keep its attribution
(see NOTICE.md). Its exact column names are not hard-coded: pass --column,
or the first column whose header contains "name" or "nama" is used.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Optional


def _rows(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as fh:
            return list(csv.DictReader(fh))
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        if not lists:
            raise ValueError(f"{path}: no list of records found in JSON object")
        data = lists[0]
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise ValueError(f"{path}: expected a list of JSON objects")
    return data


def load_names(path: str, column: Optional[str] = None) -> list[str]:
    p = Path(path)
    rows = _rows(p)
    if not rows:
        return []
    columns = list(rows[0].keys())
    if column is None:
        column = next((c for c in columns if "name" in c.lower() or "nama" in c.lower()), None)
    if column is None or column not in columns:
        raise ValueError(f"{p.name}: pick a name column with --column; available: {columns}")
    seen: dict[str, None] = {}
    for r in rows:
        name = str(r.get(column) or "").strip()
        if name:
            seen.setdefault(name, None)
    return list(seen)
