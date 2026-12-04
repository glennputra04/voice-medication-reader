"""Reminder times and iCalendar export for an accepted dosing."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from .schema import Dosing

# Fixed anchors for once-daily doses tied to a time of day. Adjust per patient.
TIMING_ANCHORS = {"bedtime": "21:00", "night": "19:00", "morning": "07:00"}


@dataclass
class ReminderTime:
    day_offset: int   # 0 = same day as the first dose, 1 = after midnight
    hhmm: str


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def schedule(d: Dosing, start: str = "07:00") -> list[ReminderTime]:
    """Evenly spaced daily reminders. As-needed medication gets no scheduled reminder."""
    if d.as_needed:
        return []
    if d.interval_hours:
        step = d.interval_hours * 60
        count = d.frequency_per_day or max(1, 24 // d.interval_hours)
    elif d.frequency_per_day:
        count = d.frequency_per_day
        step = 24 * 60 // count
        if count == 1 and d.timing in TIMING_ANCHORS:
            start = TIMING_ANCHORS[d.timing]
    else:
        return []
    base = _minutes(start)
    out = []
    for k in range(count):
        day, minute = divmod(base + k * step, 24 * 60)
        out.append(ReminderTime(day, f"{minute // 60:02d}:{minute % 60:02d}"))
    return out


def _escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _fold(line: str) -> str:
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts, cur = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > (75 if not parts else 74):
            parts.append(cur.decode("utf-8"))
            cur = b""
        cur += b
    parts.append(cur.decode("utf-8"))
    return "\r\n ".join(parts)


def to_ics(times: list[ReminderTime], summary: str, description: str,
           first_day: Optional[date] = None, duration_days: Optional[int] = None) -> str:
    first_day = first_day or date.today()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//signa-reader//ID", "CALSCALE:GREGORIAN"]
    for t in times:
        day = first_day + timedelta(days=t.day_offset)
        rrule = f"FREQ=DAILY;COUNT={duration_days}" if duration_days else "FREQ=DAILY"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uuid.uuid4()}@signa-reader",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{day:%Y%m%d}T{t.hhmm.replace(':', '')}00",
            "DURATION:PT5M",
            f"RRULE:{rrule}",
            f"SUMMARY:{_escape(summary)}",
            f"DESCRIPTION:{_escape(description)}",
            "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_escape(summary)}",
            "TRIGGER:PT0M", "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"
