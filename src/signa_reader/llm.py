"""LLM signa parser over any OpenAI-compatible chat completions endpoint.

Configure with environment variables:
  SIGNA_LLM_MODEL     required, e.g. "gpt-4o-mini" or "llama3.1" (Ollama)
  SIGNA_LLM_BASE_URL  default https://api.openai.com/v1 (Ollama: http://localhost:11434/v1)
  SIGNA_LLM_API_KEY   required for hosted APIs
  SIGNA_LLM_CACHE     optional JSON file; caches responses so evaluations are reproducible
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional, Protocol

from .checks import missing_required, range_errors
from .normalize import normalize_text
from .schema import INDICATIONS, ROUTES, SITES, TIMINGS, UNITS, Dosing, ParseResult

SYSTEM_PROMPT = f"""You convert one prescription signa (Latin abbreviations, possibly mixed with Indonesian) into JSON.
Return ONLY a JSON object with exactly these keys:
  dose (number or null), dose_unit (one of {list(UNITS)} or null),
  frequency_per_day (integer or null), interval_hours (integer or null),
  as_needed (boolean), route (one of {list(ROUTES)} or null),
  site (one of {list(SITES)} or null), timing (one of {list(TIMINGS)} or null),
  duration_days (integer or null), indication (one of {list(INDICATIONS)} or null),
  evidence (object: for every non-null field, the exact substring of the input it came from),
  confidence (number 0..1, your certainty that every field is correct).
Rules:
- "dd" means per day: "3 dd 1" = 3 times a day, 1 unit each time.
- Use null for anything not written. Do not guess. Route may be implied by the unit or site.
- If a label dosage form is given, use it only when the signa omits the unit or route.
- If a token has more than one plausible meaning, lower confidence."""


class LLMClient(Protocol):
    model: str

    def complete_json(self, system: str, user: str) -> dict[str, Any]: ...


class OpenAICompatibleClient:
    def __init__(self, model: str, base_url: str = "https://api.openai.com/v1",
                 api_key: str = "", timeout: float = 60, cache_path: Optional[str] = None):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.cache_path = Path(cache_path) if cache_path else None
        self._cache: dict[str, Any] = {}
        if self.cache_path and self.cache_path.exists():
            self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))

    @classmethod
    def from_env(cls) -> Optional["OpenAICompatibleClient"]:
        model = os.environ.get("SIGNA_LLM_MODEL")
        if not model:
            return None
        return cls(model=model,
                   base_url=os.environ.get("SIGNA_LLM_BASE_URL", "https://api.openai.com/v1"),
                   api_key=os.environ.get("SIGNA_LLM_API_KEY", ""),
                   cache_path=os.environ.get("SIGNA_LLM_CACHE"))

    def complete_json(self, system: str, user: str) -> dict[str, Any]:
        key = hashlib.sha256(f"{self.model}\n{system}\n{user}".encode()).hexdigest()
        if key in self._cache:
            return self._cache[key]
        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(f"{self.base_url}/chat/completions",
                                     data=json.dumps(payload).encode("utf-8"), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.load(resp)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"LLM HTTP {exc.code}: {body}") from exc
        content = data["choices"][0]["message"]["content"]
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
        result = json.loads(content)
        self._cache[key] = result
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(self._cache, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
        return result


def build_user_prompt(text: str, form: Optional[str]) -> str:
    return f"Signa: {text}\nLabel dosage form: {form or 'unknown'}"


def coerce_output(obj: Any) -> tuple[Dosing, float, dict[str, str], list[str]]:
    """Strictly validate raw LLM JSON. Any type or vocabulary violation is an error."""
    errors: list[str] = []
    if not isinstance(obj, dict):
        return Dosing(), 0.0, {}, ["LLM output is not a JSON object"]

    def enum(name: str, allowed: tuple[str, ...]) -> Optional[str]:
        v = obj.get(name)
        if v is None:
            return None
        if v not in allowed:
            errors.append(f"{name} {v!r} not in schema")
            return None
        return v

    def number(name: str, integer: bool) -> Any:
        v = obj.get(name)
        if v is None:
            return None
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            errors.append(f"{name} {v!r} is not a number")
            return None
        if integer:
            if not float(v).is_integer():
                errors.append(f"{name} {v!r} is not an integer")
                return None
            return int(v)
        return float(v)

    as_needed = obj.get("as_needed", False)
    if not isinstance(as_needed, bool):
        errors.append(f"as_needed {as_needed!r} is not a boolean")
        as_needed = False

    dosing = Dosing(
        dose=number("dose", integer=False),
        dose_unit=enum("dose_unit", UNITS),
        frequency_per_day=number("frequency_per_day", integer=True),
        interval_hours=number("interval_hours", integer=True),
        as_needed=as_needed,
        route=enum("route", ROUTES),
        site=enum("site", SITES),
        timing=enum("timing", TIMINGS),
        duration_days=number("duration_days", integer=True),
        indication=enum("indication", INDICATIONS),
    )
    conf = obj.get("confidence")
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        errors.append(f"confidence {conf!r} invalid")
        conf = 0.0
    raw_ev = obj.get("evidence") or {}
    evidence = ({k: v for k, v in raw_ev.items() if isinstance(k, str) and isinstance(v, str)}
                if isinstance(raw_ev, dict) else {})
    return dosing, float(conf), evidence, errors


def parse_llm(text: str, client: LLMClient, form: Optional[str] = None,
              threshold: float = 0.8) -> ParseResult:
    """LLM-only parse. Also used as the baseline in evaluation."""
    normalized = normalize_text(text)
    try:
        obj = client.complete_json(SYSTEM_PROMPT, build_user_prompt(text, form))
    except Exception as exc:  # network, HTTP or JSON failure: never crash, fall back
        return ParseResult(Dosing(), 0.0, "llm", normalized=normalized,
                           errors=[f"LLM call failed: {exc}"])
    dosing, conf, evidence, errors = coerce_output(obj)
    if errors:
        return ParseResult(Dosing(), 0.0, "llm", normalized=normalized, errors=errors)
    missing = missing_required(dosing)
    errors = range_errors(dosing)
    return ParseResult(dosing, conf, "llm",
                       accepted=not missing and not errors and conf >= threshold,
                       normalized=normalized, missing=missing, errors=errors,
                       evidence=evidence)
