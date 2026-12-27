import pytest

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from app.faq import answer, get_retriever, load_chunks, retrieve
from app.storage import (
    MONGO_HUMAN_CASES_QUERY,
    SCHEDULE_SQL,
    InMemoryStore,
    MongoLogStore,
    PostgresStore,
    build_storage,
    human_cases_query,
)


# --- RAG / FAQ tests ---------------------------------------------------------

def test_faq_uses_langchain_retriever():
    retriever = get_retriever(k=2)
    assert isinstance(retriever, BaseRetriever)
    docs = retriever.invoke("What are your visit timings?")
    assert docs
    assert all(isinstance(d, Document) for d in docs)
    assert docs[0].metadata["source"] == "faq.md"
    assert docs[0].metadata["score"] > 0


def test_faq_loads_chunks():
    chunks = load_chunks()
    assert len(chunks) >= 3
    assert any("299" in c for c in chunks)
    assert any("after inspection" in c.lower() for c in chunks)


def test_faq_retrieve_matches_cost_and_hinglish():
    hits = retrieve("How much will the repair cost?", k=2)
    assert hits
    assert any("cost" in chunk.lower() or "299" in chunk for chunk, _ in hits)

    hinglish_hits = retrieve("kitna kharcha hoga?", k=2)
    assert hinglish_hits
    assert any("cost" in chunk.lower() or "299" in chunk for chunk, _ in hinglish_hits)


def test_faq_retrieve_matches_hours_and_cancel():
    time_hits = retrieve("What are your visit timings?", k=2)
    assert time_hits
    assert any("9 am" in chunk.lower() or "slot" in chunk.lower() for chunk, _ in time_hits)

    cancel_hits = retrieve("What happens if I cancel?", k=1)
    assert cancel_hits
    assert "cancel" in cancel_hits[0][0].lower()


def test_faq_answer_preserves_cost_rule_and_handles_unknown():
    cost_reply = answer("How much will the repair cost?")
    assert "299" in cost_reply
    assert "after inspection" in cost_reply.lower()
    assert "follow up" in cost_reply.lower()

    unknown_reply = answer("Do you deliver pizza on Mars?")
    assert "faq" in unknown_reply.lower()
    assert "follow up" in unknown_reply.lower()


# --- Storage tests (no Docker required) --------------------------------------

def test_inmemory_schedule_and_no_double_booking():
    store = InMemoryStore()
    schedule = store.get_schedule()
    assert len(schedule) == 10

    with pytest.raises(ValueError, match="Double booking"):
        store.book_visit("X1", "Ravi", "09-11")

    # Freeing C4 (Ravi 11-13) lets a waiting-list customer take that slot.
    assert store.cancel_visit("C4") == 1
    assert len(store.get_schedule()) == 9
    booked = store.book_visit("W1", "Ravi", "11-13")
    assert booked["customer"] == "W1"
    assert len(store.get_schedule()) == 10


def test_inmemory_call_responses_and_human_cases():
    store = InMemoryStore()
    saved = store.save_call_response(visit_id=1, answered=True, key_pressed="1")
    assert saved["answered"] is True
    assert saved["key_pressed"] == "1"

    store.log_event({"customer": "C1", "action": "confirmed", "reason": "Pressed 1"})
    store.log_event({"customer": "C2", "action": "human", "reason": "Urgent safety risk"})
    store.log_event({"customer": "C3", "action": "human", "reason": "Repair cost not in FAQ"})

    human_cases = store.get_human_cases()
    assert [c["customer"] for c in human_cases] == ["C2", "C3"]
    urgent = store.get_human_cases(reason_contains="urgent")
    assert [c["customer"] for c in urgent] == ["C2"]


def test_sql_and_mongo_query_helpers():
    assert "FROM schedule" in SCHEDULE_SQL
    assert "ORDER BY technician, slot" in SCHEDULE_SQL
    assert MONGO_HUMAN_CASES_QUERY == {"action": "human"}
    assert human_cases_query("urgent") == {
        "action": "human",
        "reason": {"$regex": "urgent", "$options": "i"},
    }


def test_postgres_and_mongo_adapters_with_fakes():
    executed = []

    class FakeCursor:
        description = [("technician",), ("visit_date",), ("slot",), ("customer",), ("status",)]
        rowcount = 1

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params):
            executed.append((sql, params))

        def fetchall(self):
            return [("Ravi", "2026-12-28", "09-11", "C1", "scheduled")]

    class FakeConn:
        def __init__(self):
            self.committed = 0

        def cursor(self):
            return FakeCursor()

        def commit(self):
            self.committed += 1

    conn = FakeConn()
    pg = PostgresStore(conn)
    rows = pg.get_schedule("2026-12-28")
    assert rows == [{
        "technician": "Ravi",
        "visit_date": "2026-12-28",
        "slot": "09-11",
        "customer": "C1",
        "status": "scheduled",
    }]
    pg.save_call_response(1, True, "3")
    pg.cancel_visit("C1", "2026-12-28")
    assert conn.committed == 2
    assert executed[0][0] == SCHEDULE_SQL

    class FakeCursorList(list):
        def sort(self, field, direction):
            return sorted(self, key=lambda d: d.get(field, ""), reverse=direction < 0)

    class FakeCollection:
        def __init__(self):
            self.docs = []
            self.last_query = None

        def insert_one(self, doc):
            self.docs.append(doc)

        def find(self, query):
            self.last_query = query
            return FakeCursorList([d for d in self.docs if d.get("action") == query.get("action")])

    col = FakeCollection()
    mongo = MongoLogStore(col)
    mongo.log_event({"customer": "C1", "action": "confirmed", "created_at": "2026-12-27T10:00:00Z"})
    mongo.log_event({"customer": "C2", "action": "human", "reason": "No answer", "created_at": "2026-12-27T11:00:00Z"})
    found = mongo.get_human_cases()
    assert col.last_query == {"action": "human"}
    assert [d["customer"] for d in found] == ["C2"]


def test_build_storage_falls_back_offline():
    schedule_store, log_store = build_storage(postgres_url="", mongo_url="")
    assert isinstance(schedule_store, InMemoryStore)
    assert isinstance(log_store, InMemoryStore)

def test_persisted_call_and_waitlist(monkeypatch):
    from app.main import run_persisted
    from app.extract import extract
    store = InMemoryStore()
    monkeypatch.setattr("app.graph.extract", lambda text: {**extract(text), "confidence": 0.9})
    result = run_persisted(True, "3", "16-18", store, store)
    assert result["action"] == "rescheduled"
    assert any(row["customer"] == "C4" and row["slot"] == "16-18" for row in store.get_schedule())
    assert len(store.call_responses) == 1
    from app.graph import FOLLOW_UP
    assert store.call_logs[0]["transcript"] == f"Agent: {FOLLOW_UP}\nCustomer: 16-18"
    assert store.call_logs[0]["extracted"]["slot"] == "16-18"
    assert store.call_logs[0]["action"] == "rescheduled"
    run_persisted(True, "2", "", store, store)
    assert len(store.call_responses) == 2
    assert store.fill_waitlist()
    rows = store.get_schedule()
    assert len({(row["technician"], row["slot"]) for row in rows}) == len(rows)

def test_persisted_booking_conflict_keeps_original(monkeypatch):
    from app.main import run_persisted
    from app.extract import extract
    store = InMemoryStore()
    original = store.get_schedule()
    monkeypatch.setattr("app.graph.extract", lambda text: {**extract(text), "confidence": 0.9})
    monkeypatch.setattr(store, "reschedule_visit", lambda *args: False)
    result = run_persisted(True, "3", "16-18", store, store)
    assert result["action"] == "human"
    assert store.get_schedule() == original
    assert store.call_logs[-1]["action"] == "human"

def test_cancel_without_active_visit_requires_review():
    from app.main import run_persisted
    store = InMemoryStore()
    result = run_persisted(True, "2", "", store, store, customer="missing")
    assert result["action"] == "human"
    assert "No active visit" in result["reason"]
    assert len(store.call_responses) == 1

@pytest.mark.parametrize("question,expected", [("What are your visit timings?", "9 AM"),
                                               ("Do you deliver pizza on Mars?", "follow up")])
def test_customer_questions_use_faq(monkeypatch, question, expected):
    from app.main import run
    from app.extract import extract
    monkeypatch.setattr("app.graph.extract", lambda text: {**extract(text), "confidence": 0.9})
    result = run(True, "1", question)
    assert result["action"] == "human"
    assert expected.lower() in result["message"].lower()
