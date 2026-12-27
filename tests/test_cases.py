import pytest
from app.extract import Extraction, extract
from app.main import CASES, run
from app.schedule import mock_bookings, fill_from_waitlist

REASONS = ["Wrong key", "No answer", "contradicts", "unclear", "slot full", "Urgent", "cost", "Do-not-call"]

@pytest.mark.parametrize("case,reason", list(zip(CASES, REASONS)))
def test_case(case, reason, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    r = run(*case[1:])
    assert r["action"] == "human"
    assert reason in r["reason"]
    assert r["bookings"] == mock_bookings()

def test_cancel_frees_and_waitlist_fills():
    b = mock_bookings()
    run(True, "2", "", b)
    fill_from_waitlist(b, ["W1", "W2", "W3", "W4"])
    assert "C4" not in b.values() and len(b) == 12

def test_extract_without_key_uses_safe_rule_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    details = extract("There is smoke. Do not call me again. 14-16 please.")
    assert set(details) == {
        "problem", "landmark", "slot", "language", "confidence", "urgent",
        "do_not_call", "not_home", "asks_cost", "vague_time",
    }
    assert details["slot"] == "14-16"
    assert details["urgent"] is True
    assert details["do_not_call"] is True

def test_rule_checks_override_gemini_safety_flags(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    model_result = Extraction(
        problem="no issue", landmark=None, slot="14-16", language="en",
        confidence=0.9, urgent=False, do_not_call=False, not_home=False,
        asks_cost=False, vague_time=False,
    )
    monkeypatch.setattr("app.extract._extract_with_gemini", lambda *_: model_result)
    details = extract("Smoke here. Do not call me again.")
    assert details["urgent"] is True
    assert details["do_not_call"] is True

@pytest.mark.parametrize("reply,urgent", [
    ("jaldi aana", False), ("jalne ki badbu", True),
    ("जलने की बदबू", True), ("current lag raha hai", True),
])
def test_urgency_words(monkeypatch, reply, urgent):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert extract(reply)["urgent"] is urgent

def test_schema_restricts_slot_and_language():
    from pydantic import ValidationError
    values = dict(problem=None, landmark=None, slot="14-16", language="hi",
                  confidence=0.8, urgent=False, do_not_call=False, not_home=False,
                  asks_cost=False, vague_time=False)
    assert Extraction(**values).slot == "14-16"
    for field, value in [("slot", "2-4"), ("language", "Hindi")]:
        with pytest.raises(ValidationError):
            Extraction(**{**values, field: value})

def test_ambiguous_model_time_is_not_bookable(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    result = Extraction(problem=None, landmark=None, slot="14-16", language="mixed",
                        confidence=0.5, urgent=False, do_not_call=False,
                        not_home=False, asks_cost=False, vague_time=True)
    monkeypatch.setattr("app.extract._extract_with_gemini", lambda *_: result)
    assert extract("maybe afternoon")["slot"] is None
