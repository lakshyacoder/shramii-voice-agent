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
        problem="no issue", landmark=None, slot="14-16", language="English",
        confidence=0.9, urgent=False, do_not_call=False, not_home=False,
        asks_cost=False, vague_time=False,
    )
    monkeypatch.setattr("app.extract._extract_with_gemini", lambda *_: model_result)
    details = extract("Smoke here. Do not call me again.")
    assert details["urgent"] is True
    assert details["do_not_call"] is True
