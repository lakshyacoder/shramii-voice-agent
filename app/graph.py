from typing import TypedDict
import re
from langgraph.graph import StateGraph, START, END
from .extract import extract
from .faq import answer
from .schedule import open_slots, book, release

FOLLOW_UP = "What is the appliance problem, your address landmark, and your preferred visit slot?"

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
    attempts: list[dict]
    attempt_index: int
    call_history: list[dict]
    wrong_keys: int
    no_answers: int
    handoff_queue: list[dict]
    follow_up: str

def human(reason, message="Our team will call you back."):
    return {"action": "human", "reason": reason, "message": message}

def human_node(s):
    entry = {"customer": s["customer"], "reason": s["reason"], "message": s.get("message", "")}
    return {"handoff_queue": [*s.get("handoff_queue", []), entry]}

def call(s):
    attempts = s.get("attempts", [{"answered": s["answered"], "key": s["key"], "reply": s.get("reply", "")}])
    index = s.get("attempt_index", 0)
    attempt = attempts[index]
    answered, key = attempt["answered"], attempt.get("key", "")
    update = {"answered": answered, "key": key, "reply": attempt.get("reply", s.get("reply", "")),
              "attempt_index": index + 1, "call_history": [*s.get("call_history", []), attempt]}
    if not answered:
        count = s.get("no_answers", 0) + 1
        update["no_answers"] = count
        update.update({"action": "retry"} if count < 2 and index + 1 < len(attempts)
                      else human("No answer; slot kept", ""))
        return update
    if key not in ("1", "2", "3"):
        count = s.get("wrong_keys", 0) + 1
        update["wrong_keys"] = count
        update.update({"action": "retry"} if count < 3 and index + 1 < len(attempts)
                      else human(f"Wrong key {key}; slot kept"))
        return update
    if key == "2":
        release(s["bookings"], s["customer"])
        update.update(action="cancelled", reason="Customer pressed 2",
                      message="Your visit is cancelled.", bookings=s["bookings"])
        return update
    update["action"] = ""
    return update

QUESTION_START = r"\s*(?:what|when|where|why|how|can|could|do you|does|is|are|kya|kab|kaise)\b"

def is_question(text):
    """A question mark, or a question word at the start (not anywhere in the sentence)."""
    return "?" in text or bool(re.match(QUESTION_START, text, re.I))

def detail(s):
    print(f"Agent: {FOLLOW_UP}")
    print(f"Customer: {s.get('reply', '')}")
    return {"follow_up": FOLLOW_UP, "details": extract(s.get("reply", ""))}

def decide(s):
    d, b = s["details"], s["bookings"]
    if d["urgent"]:
        return human("Urgent safety risk", "Stop using the appliance and unplug it only if safe. We are escalating this now.")
    if d["do_not_call"]:
        return human("Do-not-call request; confirm visit manually", "We will not place automated calls to you again.")
    if d["not_home"]:
        return human("Reply contradicts keypress; slot kept")
    if d["asks_cost"]:
        return human("Repair cost not in FAQ", answer(s["reply"]).removesuffix(" A team member will follow up.") + " A team member will follow up.")
    if d["vague_time"]:
        return human("Preferred time unclear", "Please choose one of: " + ", ".join(open_slots(b)))
    if is_question(s["reply"]):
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
g.add_node("human", human_node)
g.add_edge(START, "call")
g.add_conditional_edges("call", lambda s: {"retry": "call", "human": "human", "cancelled": END}.get(s.get("action"), "detail"))
g.add_edge("detail", "decide")
g.add_conditional_edges("decide", lambda s: "human" if s.get("action") == "human" else END)
g.add_edge("human", END)
agent = g.compile()

# Storage conflicts happen after the main graph; route them through the same
# real human node rather than calling the node function as an ordinary helper.
handoff_graph = StateGraph(State)
handoff_graph.add_node("human", human_node)
handoff_graph.add_edge(START, "human")
handoff_graph.add_edge("human", END)
handoff_agent = handoff_graph.compile()
