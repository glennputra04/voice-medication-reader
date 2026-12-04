import pytest

from signa_reader import FALLBACK_TEXT, parse, parse_rules, render
from signa_reader.reminders import schedule, to_ics
from signa_reader.speech import number_words


class FakeLLM:
    model = "fake"

    def __init__(self, reply):
        self.reply = reply
        self.calls = 0

    def complete_json(self, system, user):
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def llm_reply(**kw):
    base = {"dose": None, "dose_unit": None, "frequency_per_day": None, "interval_hours": None,
            "as_needed": False, "route": None, "site": None, "timing": None,
            "duration_days": None, "indication": None, "evidence": {}, "confidence": 0.95}
    base.update(kw)
    return base


@pytest.mark.parametrize("text,expect", [
    ("S 3 dd 1 tab pc", dict(dose=1, dose_unit="tablet", frequency_per_day=3, timing="after_meal")),
    ("s.t.d.d. tab I a.c.", dict(dose=1, frequency_per_day=3, timing="before_meal")),
    ("3 dd gtt II o.d.s.", dict(dose=2, dose_unit="drop", route="ophthalmic", site="both_eyes")),
    ("2 dd 1/2 tab", dict(dose=0.5, frequency_per_day=2)),
    ("3 dd 1½ tab pc", dict(dose=1.5)),
    ("q 6 h 1 tab prn dolor", dict(interval_hours=6, as_needed=True, indication="pain")),
    ("3 kali sehari 1 kapsul selama 5 hari", dict(dose_unit="capsule", duration_days=5)),
    ("2 dd u.e.", dict(route="topical", dose=None)),
])
def test_rule_accepts(text, expect):
    r = parse_rules(text)
    assert r.accepted, (r.unknown_tokens, r.missing, r.errors, r.warnings)
    for k, v in expect.items():
        assert getattr(r.dosing, k) == v


@pytest.mark.parametrize("text", [
    "4 dd gtt I od",            # od: right eye or once daily
    "3 dd c 1",                 # c: tablespoon or "with"
    "3 dd 1 tab ac pc",         # contradiction
    "3 dd 1 xyz",               # unknown token
    "3 dd",                     # missing dose
    "30 dd 1 tab",              # out of range
])
def test_rule_refuses(text):
    r = parse(text)
    assert not r.accepted
    assert render(r) == FALLBACK_TEXT


def test_hybrid_fills_ambiguous_with_grounded_llm():
    llm = FakeLLM(llm_reply(dose=1, dose_unit="drop", frequency_per_day=4, route="ophthalmic",
                            site="right_eye", evidence={"site": "od", "dose": "gtt I"}))
    r = parse("4 dd gtt I od", llm=llm, form="eye_drops")
    assert r.accepted and r.source == "hybrid" and r.dosing.site == "right_eye"


def test_hybrid_rejects_llm_disagreeing_with_rules():
    llm = FakeLLM(llm_reply(dose=2, dose_unit="drop", frequency_per_day=4, route="ophthalmic",
                            site="right_eye", evidence={"site": "od"}))
    assert not parse("4 dd gtt I od", llm=llm).accepted


def test_hybrid_rejects_ungrounded_and_low_confidence():
    ungrounded = FakeLLM(llm_reply(dose=1, dose_unit="drop", frequency_per_day=4,
                                   route="ophthalmic", site="left_eye", evidence={"site": "OS"}))
    assert not parse("4 dd gtt I od", llm=ungrounded).accepted
    low = FakeLLM(llm_reply(site="right_eye", evidence={"site": "od"}, confidence=0.4))
    assert not parse("4 dd gtt I od", llm=low).accepted


def test_hybrid_survives_bad_llm_output():
    for reply in (RuntimeError("timeout"), "not json", llm_reply(dose_unit="pill"),
                  llm_reply(frequency_per_day="three"), llm_reply(as_needed="yes")):
        assert not parse("4 dd gtt I od", llm=FakeLLM(reply)).accepted


def test_llm_not_called_when_rules_suffice_or_contradict():
    llm = FakeLLM(llm_reply())
    parse("3 dd 1 tab pc", llm=llm)
    parse("3 dd 1 tab ac pc", llm=llm)
    assert llm.calls == 0


def test_speech_templates():
    assert render(parse("S 3 dd 1 tab pc"), "Parasetamol") == \
        "Parasetamol. Minum satu tablet, tiga kali sehari, sesudah makan."
    assert number_words(1.5) == "satu setengah"
    assert number_words(0.5) == "setengah"
    assert number_words(21) == "dua puluh satu"
    assert number_words(11) == "sebelas"


def test_reminders():
    assert [t.hhmm for t in schedule(parse("3 dd 1 tab pc").dosing)] == ["07:00", "15:00", "23:00"]
    assert schedule(parse("3 dd 1 tab prn febr").dosing) == []
    assert [t.hhmm for t in schedule(parse("1 dd 1 caps hs").dosing)] == ["21:00"]
    ics = to_ics(schedule(parse("2 dd 1 tab").dosing), "Minum obat", "a, b; c", duration_days=5)
    assert ics.count("BEGIN:VEVENT") == 2 and "COUNT=5" in ics and "a\\, b\\; c" in ics
