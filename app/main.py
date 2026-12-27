from .graph import agent, human_node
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
    visit_id = schedule_store.visit_id(customer)
    rows = schedule_store.get_schedule()
    bookings = {(row["technician"], row["slot"]): row["customer"] for row in rows}
    result = run(answered, key, reply, bookings=dict(bookings), customer=customer, attempts=attempts)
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
        result.update(human_node(result))
    result["bookings"] = {(row["technician"], row["slot"]): row["customer"]
                          for row in schedule_store.get_schedule()}
    log_store.log_event({"customer": customer, "answered": result["answered"], "key": result["key"],
                         "transcript": result["reply"], "extracted": result.get("details"),
                         "attempts": result["call_history"], "handoff_queue": result.get("handoff_queue", []),
                         "action": result["action"], "reason": result["reason"],
                         "message": result["message"]})
    return result

if __name__ == "__main__":
    schedule_store, log_store = build_storage()
    for name, *args in CASES:
        r = run_persisted(*args, schedule_store, log_store)
        print(f"{name}: {r['action']} | {r['reason']} | {r['message']}")
    run_persisted(True, "2", "", schedule_store, log_store)
    for assignment in schedule_store.fill_waitlist():
        log_store.log_event({"action": "waitlist_booked", "reason": "Next on waiting list",
                             "assignment": assignment})
        print(assignment)
