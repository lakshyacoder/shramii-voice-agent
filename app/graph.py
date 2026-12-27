from typing import TypedDict
import re
from langgraph.graph import StateGraph, START, END
from .extract import extract
from .faq import answer
from .schedule import open_slots, book, release

class State(TypedDict, total=False):
    customer: str
    answered: bool
    key: str
    reply: str
    bookings: dict
    details: dict
    action: str   # confirmed | cancelled | rescheduled | human
    reason: str
    message: str

def human(reason, message="Our team will call you back."):
    return {"action": "human", "reason": reason, "message": message}

def call(s):
    if not s["answered"]:
        return human("No answer; slot kept", "")
    if s["key"] not in ("1", "2", "3"):
        return human(f"Wrong key {s['key']}; slot kept")
    if s["key"] == "2":
        release(s["bookings"], s["customer"])
        return {"action": "cancelled", "reason": "Customer pressed 2",
                "message": "Your visit is cancelled.", "bookings": s["bookings"]}
    return {}

def detail(s):
    return {"details": extract(s.get("reply", ""))}

def decide(s):
    d, b = s["details"], s["bookings"]
    if d["urgent"]:
        return human("Urgent safety risk", "Stop using the appliance and unplug it only if safe. We are escalating this now.")
    if d["do_not_call"]:
        return human("Do-not-call request; confirm visit manually", "We will not place automated calls to you again.")
    if d["not_home"]:
        return human("Reply contradicts keypress; slot kept")
    if d["asks_cost"]:
        return human("Repair cost not in FAQ", answer(s["reply"]))
    if d["vague_time"]:
        return human("Preferred time unclear", "Please choose one of: " + ", ".join(open_slots(b)))
    if re.search(r"\?|\b(?:what|when|where|why|how|can|could|do|does|is|are|kya|kab|kaise)\b", s["reply"], re.I):
        response = answer(s["reply"])
        if "a team member will follow up" in response.lower():
            return human("Question not answered in FAQ", response)
        return human("Customer question answered; visit needs confirmation", response)
    if d["confidence"] < 0.6:
        return human("Extraction confidence below 0.6; manual review needed")
    if s["key"] == "3":
        want = d["slot"]
        if not want:
            return human("No new slot given")
        if want not in open_slots(b):
            return human("Requested slot full; old slot kept", "That slot is full. Open: " + ", ".join(open_slots(b)))
        release(b, s["customer"])
        book(b, want, s["customer"])
        return {"action": "rescheduled", "reason": f"{want} was free", "message": f"Moved to {want}.", "bookings": b}
    return {"action": "confirmed", "reason": "Pressed 1, no conflicts", "message": "Your visit is confirmed."}

g = StateGraph(State)
g.add_node("call", call)
g.add_node("detail", detail)
g.add_node("decide", decide)
g.add_edge(START, "call")
g.add_conditional_edges("call", lambda s: END if s.get("action") else "detail")
g.add_edge("detail", "decide")
g.add_edge("decide", END)
agent = g.compile()
