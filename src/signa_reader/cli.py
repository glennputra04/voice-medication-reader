"""Command line interface: python -m signa_reader <command> ..."""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

from .evaluate import evaluate, load_gold, summary_table
from .hybrid import parse
from .lexicon import FORMS
from .llm import OpenAICompatibleClient, parse_llm
from .reminders import schedule, to_ics
from .rules import parse_rules
from .speech import render


def _client(args):
    return None if getattr(args, "no_llm", False) else OpenAICompatibleClient.from_env()


def _add_signa_args(p):
    p.add_argument("signa", help='signa text, e.g. "3 dd 1 tab pc"')
    p.add_argument("--form", choices=sorted(FORMS), help="dosage form printed on the label")
    p.add_argument("--drug", help="drug name to read before the instruction")
    p.add_argument("--no-llm", action="store_true", help="rule parser only")


def cmd_parse(args) -> int:
    res = parse(args.signa, llm=_client(args), form=args.form)
    print(json.dumps(res.to_dict(), indent=2))
    print("\nSpeech:", render(res, args.drug))
    return 0 if res.accepted else 2


def cmd_speak(args) -> int:
    from .tts import synthesize
    res = parse(args.signa, llm=_client(args), form=args.form)
    text = render(res, args.drug)
    print(text)
    path = synthesize(text, args.out, engine=args.engine)
    if path:
        print(f"audio written to {path}")
    return 0 if res.accepted else 2


def cmd_remind(args) -> int:
    res = parse(args.signa, llm=_client(args), form=args.form)
    if not res.accepted:
        print(render(res))
        print("No reminders created: the instruction was not confidently understood.")
        return 2
    times = schedule(res.dosing, start=args.start)
    if not times:
        print("No scheduled reminders (as-needed medication or no frequency).")
        return 0
    for t in times:
        print(t.hhmm + (" (+1 hari)" if t.day_offset else ""))
    if args.ics:
        summary = f"Minum obat: {args.drug}" if args.drug else "Waktunya minum obat"
        first = date.fromisoformat(args.date) if args.date else None
        Path(args.ics).parent.mkdir(parents=True, exist_ok=True)
        Path(args.ics).write_text(
            to_ics(times, summary, render(res, args.drug), first, res.dosing.duration_days),
            encoding="utf-8", newline="")
        print(f"calendar written to {args.ics}")
    return 0


def cmd_eval(args) -> int:
    items = load_gold(args.gold)
    client = OpenAICompatibleClient.from_env()
    wanted = [s.strip() for s in args.systems.split(",") if s.strip()]
    systems = {}
    for name in wanted:
        if name == "rule":
            systems["rule"] = lambda t, f: parse_rules(t, f)
        elif name == "llm":
            if client is None:
                print("skipping 'llm': set SIGNA_LLM_MODEL (see README)", file=sys.stderr)
                continue
            systems["llm"] = lambda t, f: parse_llm(t, client, f, threshold=args.llm_threshold)
        elif name == "hybrid":
            if client is None:
                print("note: 'hybrid' runs without an LLM (rule + fallback only)", file=sys.stderr)
            systems["hybrid"] = lambda t, f: parse(t, client, f, llm_threshold=args.llm_threshold)
        else:
            print(f"unknown system {name!r}", file=sys.stderr)
            return 1
    report = evaluate(items, systems)
    report["llm_model"] = client.model if client else None
    print(f"N = {report['n']} instructions, pharmacist-validated: {report['validated']}")
    if report["validated"] < report["n"]:
        print("WARNING: not every item is pharmacist-validated. Do not report these numbers.")
    print(summary_table(report))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"full report written to {args.out}")
    return 0


def cmd_tts_names(args) -> int:
    from .drugs import load_names
    from .tts import synthesize
    names = load_names(args.dataset, args.column)[: args.limit or None]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ext = "mp3" if args.engine == "gtts" else "wav"
    with (out / "listening_sheet.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["name", "file", "pronounced_correctly", "notes"])
        for i, name in enumerate(names, 1):
            slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40]
            path = out / f"{i:04d}_{slug}.{ext}"
            synthesize(name, str(path), engine=args.engine)
            w.writerow([name, path.name, "", ""])
    print(f"{len(names)} names synthesized into {out}; fill in listening_sheet.csv")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="signa-reader", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("parse", help="parse a signa and show structured dosing + speech text")
    _add_signa_args(sp)
    sp.set_defaults(func=cmd_parse)

    sp = sub.add_parser("speak", help="parse and read aloud in Indonesian")
    _add_signa_args(sp)
    sp.add_argument("--out", help="audio file to write (default: speak live / speech.mp3 for gtts)")
    sp.add_argument("--engine", default="auto", choices=["auto", "gtts", "pyttsx3", "none"])
    sp.set_defaults(func=cmd_speak)

    sp = sub.add_parser("remind", help="reminder times and optional .ics calendar")
    _add_signa_args(sp)
    sp.add_argument("--start", default="07:00", help="time of the first dose, HH:MM")
    sp.add_argument("--date", help="first day, YYYY-MM-DD (default today)")
    sp.add_argument("--ics", help="write an iCalendar file")
    sp.set_defaults(func=cmd_remind)

    sp = sub.add_parser("eval", help="compare rule / llm / hybrid on a gold JSONL set")
    sp.add_argument("gold")
    sp.add_argument("--systems", default="rule,llm,hybrid")
    sp.add_argument("--llm-threshold", type=float, default=0.8)
    sp.add_argument("--out", help="write the full JSON report here")
    sp.set_defaults(func=cmd_eval)

    sp = sub.add_parser("tts-names", help="synthesize drug names for a pronunciation test")
    sp.add_argument("dataset", help="CSV or JSON, e.g. the Pharma-safe Index Dataset")
    sp.add_argument("--column", help="column holding the drug name")
    sp.add_argument("--out", default="out/tts_names")
    sp.add_argument("--limit", type=int, default=0)
    sp.add_argument("--engine", default="gtts", choices=["gtts", "pyttsx3"])
    sp.set_defaults(func=cmd_tts_names)

    args = p.parse_args(argv)
    if getattr(args, "start", None) and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", args.start):
        p.error("--start must be HH:MM")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
