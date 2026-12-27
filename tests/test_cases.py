import pytest
from app.main import CASES, run
from app.schedule import mock_bookings, fill_from_waitlist

REASONS = ["Wrong key", "No answer", "contradicts", "unclear", "slot full", "Urgent", "cost", "Do-not-call"]

@pytest.mark.parametrize("case,reason", zip(CASES, REASONS))
def test_case(case, reason):
    r = run(*case[1:])
    assert r["action"] == "human"
    assert reason in r["reason"]
    assert r["bookings"] == mock_bookings()

def test_cancel_frees_and_waitlist_fills():
    b = mock_bookings()
    run(True, "2", "", b)
    fill_from_waitlist(b, ["W1", "W2", "W3", "W4"])
    assert "C4" not in b.values() and len(b) == 12
