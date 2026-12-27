"""Run a repeatable, explicitly scripted day against the configured stores."""
from pathlib import Path
from contextlib import nullcontext
import os
import sys
from unittest.mock import patch
from uuid import uuid4

from .extract import Extraction, _rule_flags
from .main import run_persisted
from .storage import PostgresStore, build_storage

HINDI = "हाँ, वॉशिंग मशीन पानी नहीं निकाल रही है, मंदिर के पास घर है, 09-11 ठीक है।"
HINGLISH = "Haan, mera fridge thanda nahi kar raha, ghar school ke paas hai, 16-18 please."
CASES = [
    ("C1", [{"answered": True, "key": "1", "reply": HINDI}]),
    ("C2", [{"answered": True, "key": "3", "reply": HINGLISH}]),
    ("C3", [{"answered": True, "key": "2"}]),
    ("C4", [{"answered": False, "key": ""}] * 2),
    ("C5", [{"answered": True, "key": "7"}] * 3),
    ("C6", [{"answered": True, "key": "1", "reply": "There is smoke"}]),
    *[(f"C{i}", [{"answered": True, "key": "1", "reply": "Yes, I will be home"}]) for i in range(7, 11)],
]


def scripted_extract(text):
    """Use known mock details for this scenario; safety flags still use rules."""
    details = _rule_flags(text)
    details.update(confidence=1.0, language="en")
    if text == HINDI:
        details.update(problem="Washing machine does not drain", landmark="Near the temple", language="hi")
    elif text == HINGLISH:
        details.update(problem="Fridge is not cooling", landmark="Near the school", language="mixed")
    return Extraction(**details).model_dump()


def run_day(schedule, logs, live=False):
    reasons = {}
    with (nullcontext() if live else patch("app.graph.extract", scripted_extract)):
        for customer, attempts in CASES:
            first = attempts[0]
            result = run_persisted(first["answered"], first.get("key", ""), first.get("reply", ""),
                                   schedule, logs, customer=customer, attempts=attempts)
            reasons[customer] = result["reason"]
            print(f"{customer}: {result['action']} | {result['reason']}")
    for assignment in schedule.fill_waitlist():
        customer = assignment.split(" -> ", 1)[0]
        reasons[customer] = "Next on waiting list; slot available"
        logs.log_event({"customer": customer, "action": "waitlist_booked", "reason": reasons[customer],
                        "assignment": assignment})
    print("Final schedule:")
    for row in schedule.get_schedule():
        print(f"{row['technician']} {row['slot']} {row['customer']}: {reasons[row['customer']]}")
    print("Still waiting: " + (", ".join(schedule.get_waitlist()) or "none"))
    return reasons


def main():
    live = "--live" in sys.argv[1:]
    if live and not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY is required for make day-live")
    schedule, logs = build_storage()
    if not isinstance(schedule, PostgresStore) or not hasattr(logs, "collection"):
        raise RuntimeError("make day requires the configured PostgreSQL and MongoDB stores")
    from psycopg import sql
    schema = "day_" + uuid4().hex
    root = Path(__file__).resolve().parent.parent
    with schedule.conn.cursor() as cur:
        cur.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        cur.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        cur.execute((root / "db/schema.sql").read_text())
        cur.execute((root / "db/seed.sql").read_text())
    schedule.conn.commit()
    print(("Live Gemini extraction" if live else "Scripted mock extraction") + "; each day has a separate database schema.")
    run_day(schedule, logs, live=live)
    logs.log_event({"action": "day_completed", "schema": schema, "mode": "live" if live else "scripted"})


if __name__ == "__main__":
    main()
