import pytest
from app.extract import Extraction, extract
from app.main import CASES, run
from app.schedule import mock_bookings, fill_from_waitlist

REASONS = ["Wrong key", "No answer", "contradicts", "unclear", "slot full", "Urgent", "cost", "Do-not-call"]

@pytest.mark.parametrize("case,reason", list(zip(CASES, REASONS)))
def test_case(case, reason, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("app.graph.extract", lambda text: {**extract(text), "confidence": 0.9})
    r = run(*case[1:])
    assert r["action"] == "human"
    assert reason in r["reason"]
    assert r["bookings"] == mock_bookings()
    assert r["handoff_queue"][0]["reason"] == r["reason"]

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
    ("jal raha hai", True), ("jal gaya", True), ("dhuan", True), ("धुआं", True),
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

def test_model_can_raise_safety_and_consent_flags(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    result = Extraction(problem=None, landmark=None, slot=None, language="en",
                        confidence=0.8, urgent=True, do_not_call=True,
                        not_home=False, asks_cost=False, vague_time=False)
    monkeypatch.setattr("app.extract._extract_with_gemini", lambda *_: result)
    details = extract("Something unusual")
    assert details["urgent"] is True
    assert details["do_not_call"] is True

def test_model_failure_logs_type_without_secret(monkeypatch, caplog):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    def fail(*args):
        raise ValueError("secret-test-key")
    monkeypatch.setattr("app.extract._extract_with_gemini", fail)
    assert extract("smoke")["urgent"] is True
    assert "ValueError" in caplog.text
    assert "secret-test-key" not in caplog.text

@pytest.mark.parametrize("configured,expected", [(None, "gemini-3.5-flash-lite"), ("custom-model", "custom-model")])
def test_model_configuration(monkeypatch, configured, expected):
    import sys
    from types import SimpleNamespace
    from app.extract import _extract_with_gemini

    captured = {}
    class FakeModel:
        def __init__(self, **kwargs):
            captured.update(kwargs)
        def with_structured_output(self, *args, **kwargs):
            return self
        def invoke(self, messages):
            return None
    monkeypatch.setitem(sys.modules, "langchain_google_genai", SimpleNamespace(ChatGoogleGenerativeAI=FakeModel))
    if configured is None:
        monkeypatch.delenv("GEMINI_MODEL", raising=False)
    else:
        monkeypatch.setenv("GEMINI_MODEL", configured)
    _extract_with_gemini("hello", "test-key")
    assert captured["model"] == expected

@pytest.mark.parametrize("key,slot,action", [("1", None, "confirmed"), ("3", "16-18", "rescheduled")])
def test_confident_extraction_allows_visit(monkeypatch, key, slot, action):
    details = {**extract(""), "slot": slot, "confidence": 0.6}
    monkeypatch.setattr("app.graph.extract", lambda text: details)
    result = run(True, key, "request")
    assert result["action"] == action
    if key == "3":
        assert any(s == slot and customer == "C4" for (_, s), customer in result["bookings"].items())

@pytest.mark.parametrize("key", ["1", "3"])
def test_low_confidence_keeps_booking_for_human(monkeypatch, key):
    details = {**extract(""), "slot": "16-18", "confidence": 0.59}
    monkeypatch.setattr("app.graph.extract", lambda text: details)
    result = run(True, key, "request")
    assert result["action"] == "human"
    assert "confidence" in result["reason"].lower()
    assert result["bookings"] == mock_bookings()

@pytest.mark.parametrize("key", ["1", "3"])
def test_model_failure_routes_to_human(monkeypatch, key):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    def fail(*args):
        raise RuntimeError("model unavailable")
    monkeypatch.setattr("app.extract._extract_with_gemini", fail)
    result = run(True, key, "16-18")
    assert result["action"] == "human"
    assert "confidence" in result["reason"].lower()
    assert result["bookings"] == mock_bookings()

@pytest.mark.parametrize("flag,reason", [("urgent", "Urgent"), ("do_not_call", "Do-not-call"),
                                        ("not_home", "contradicts"), ("asks_cost", "cost"),
                                        ("vague_time", "unclear")])
def test_flags_take_priority_over_low_confidence(monkeypatch, flag, reason):
    details = {**extract(""), flag: True, "confidence": 0.0}
    monkeypatch.setattr("app.graph.extract", lambda text: details)
    result = run(True, "1", "request")
    assert result["action"] == "human"
    assert reason in result["reason"]
    assert result["handoff_queue"][0]["reason"] == result["reason"]

def test_wrong_key_reprompt_then_valid_response(monkeypatch):
    monkeypatch.setattr("app.graph.extract", lambda text: {**extract(text), "confidence": 0.9})
    attempts = [{"answered": True, "key": "7"}, {"answered": True, "key": "8"},
                {"answered": True, "key": "1", "reply": "yes"}]
    result = run(True, "7", "", attempts=attempts)
    assert result["action"] == "confirmed"
    assert result["call_history"] == attempts
    assert not result.get("handoff_queue")

def test_wrong_key_limit_routes_through_human_node():
    attempts = [{"answered": True, "key": "7"}] * 4
    result = run(True, "7", "", attempts=attempts)
    assert len(result["call_history"]) == 3
    assert result["action"] == "human"
    assert result["handoff_queue"][0]["reason"] == result["reason"]
    assert result["bookings"] == mock_bookings()

def test_no_answer_retry_then_answer(monkeypatch):
    monkeypatch.setattr("app.graph.extract", lambda text: {**extract(text), "confidence": 0.9})
    attempts = [{"answered": False, "key": ""}, {"answered": True, "key": "1"}]
    result = run(False, "", "", attempts=attempts)
    assert result["action"] == "confirmed"
    assert result["call_history"] == attempts

def test_no_answer_retry_limit_preserves_slot():
    attempts = [{"answered": False, "key": ""}] * 3
    result = run(False, "", "", attempts=attempts)
    assert len(result["call_history"]) == 2
    assert result["action"] == "human"
    assert result["handoff_queue"][0]["reason"] == "No answer; slot kept"
    assert result["bookings"] == mock_bookings()

def test_persisted_attempts_and_handoff_queue():
    from app.main import run_persisted
    from app.storage import InMemoryStore
    store = InMemoryStore()
    attempts = [{"answered": True, "key": "7"}, {"answered": True, "key": "8"},
                {"answered": True, "key": "9"}]
    result = run_persisted(True, "7", "", store, store, attempts=attempts)
    assert [row["key_pressed"] for row in store.call_responses] == ["7", "8", "9"]
    assert store.call_logs[-1]["handoff_queue"] == result["handoff_queue"]
    assert store.get_human_cases()[0]["reason"] == result["reason"]
