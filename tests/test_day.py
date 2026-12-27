from app.day import CASES, HINDI, run_day
from app.storage import InMemoryStore


def test_day_calls_all_customers_and_prints_reasons(capsys):
    store = InMemoryStore()
    reasons = run_day(store, store)
    output = capsys.readouterr().out
    assert [customer for customer, _ in CASES] == [f"C{i}" for i in range(1, 11)]
    assert "C1: confirmed" in output
    assert "C2: rescheduled" in output
    assert "C3: cancelled" in output
    assert "C4: human | No answer" in output
    assert "C5: human | Wrong key" in output
    assert "C6: human | Urgent" in output
    assert "Still waiting: W4" in output
    assert len(store.get_schedule()) == 12
    for row in store.get_schedule():
        assert f"{row['technician']} {row['slot']} {row['customer']}: {reasons[row['customer']]}" in output
    hindi = next(doc for doc in store.call_logs if doc.get("customer") == "C1")
    assert hindi["transcript"] == HINDI
    assert hindi["extracted"]["language"] == "hi"
    assert hindi["extracted"]["problem"] and hindi["extracted"]["landmark"]
    assert len(store.call_responses) == 13


def test_storage_conflict_uses_handoff_graph(monkeypatch):
    from app import main
    from app.extract import extract
    store = InMemoryStore()
    monkeypatch.setattr("app.graph.extract", lambda text: {**extract(text), "confidence": 0.9})
    monkeypatch.setattr(store, "reschedule_visit", lambda *args: False)
    calls = []
    real_invoke = main.handoff_agent.invoke
    monkeypatch.setattr(main.handoff_agent, "invoke", lambda state: (calls.append(state["reason"]), real_invoke(state))[1])
    result = main.run_persisted(True, "3", "16-18", store, store)
    assert calls == ["Requested slot unavailable; original booking kept"]
    assert result["handoff_queue"][0]["reason"] == calls[0]
