from .graph import agent, handoff_agent
from .schedule import mock_bookings
from .storage import build_storage

CASES = [("1 presses 7", True, "7", ""), ("2 no answer", False, "", ""),
         ("3 not home", True, "1", "Actually, I will not be home"),
         ("4 vague", True, "1", "Come sometime after lunch, maybe"),
         ("5 full slot", True, "3", "09-11 please"),
         ("6 burning", True, "1", "There is a burning smell"),
         ("7 cost", True, "1", "How much will the repair cost?"),
         ("8 stop", True, "1", "Do not call me again")]

def run(answered, key, reply, bookings=None, customer="C4", attempts=None):
    return agent.invoke({"customer": customer, "answered": answered, "key": key, "reply": reply,
                         "attempts": attempts if attempts is not None else [{"answered": answered, "key": key, "reply": reply}],
                         "bookings": mock_bookings() if bookings is None else bookings})

def run_persisted(answered, key, reply, schedule_store, log_store, customer="C4", attempts=None):
    """Record the call, ask the graph for a decision, then apply it in storage."""
    if schedule_store.is_do_not_call(customer):
        result = {"customer": customer, "action": "human", "message": "",
                  "reason": "Do-not-call flag set; not dialled, confirm manually"}
        result.update(handoff_agent.invoke(result))
        log_store.log_event(dict(result))
        return result
    visit_id = schedule_store.visit_id(customer)
    rows = schedule_store.get_schedule()
    bookings = {(row["technician"], row["slot"]): row["customer"] for row in rows}
    result = run(answered, key, reply, bookings=dict(bookings), customer=customer, attempts=attempts)
    if result.get("details", {}).get("do_not_call"):
        schedule_store.set_do_not_call(customer)
    for attempt in result["call_history"]:
        schedule_store.save_call_response(visit_id, attempt["answered"], attempt.get("key", ""))
    if result["action"] == "cancelled":
        if not schedule_store.cancel_visit(customer):
            result.update(action="human", reason="No active visit found to cancel",
                          message="Our team will review your cancellation.")
    elif result["action"] == "rescheduled":
        slot = result["details"]["slot"]
        if not schedule_store.reschedule_visit(customer, slot):
            result.update(action="human", reason="Requested slot unavailable; original booking kept",
                          message="Our team will call you back.")
    if result["action"] == "human" and not result.get("handoff_queue"):
        result.update(handoff_agent.invoke(result))
    result["bookings"] = {(row["technician"], row["slot"]): row["customer"]
                          for row in schedule_store.get_schedule()}
    transcript = (f"Agent: {result['follow_up']}\nCustomer: {result['reply']}"
                  if result.get("follow_up") else result["reply"])
    log_store.log_event({"customer": customer, "answered": result["answered"], "key": result["key"],
                         "transcript": transcript, "extracted": result.get("details"),
                         "attempts": result["call_history"], "handoff_queue": result.get("handoff_queue", []),
                         "action": result["action"], "reason": result["reason"],
                         "message": result["message"]})
    return result

if __name__ == "__main__":
    import sys
    from contextlib import nullcontext
    from unittest.mock import patch
    from .extract import _rule_flags
    live = "--live" in sys.argv[1:]
    print("Eight independent mock cases: " + ("live Gemini." if live else "scripted extraction."))
    scripted = lambda text: {**_rule_flags(text), "confidence": 1.0}
    for name, *args in CASES:
        with (nullcontext() if live else patch("app.graph.extract", scripted)):
            r = run(*args)
        print(f"{name}: {r['action']} | {r['reason']} | {r['message']}")
