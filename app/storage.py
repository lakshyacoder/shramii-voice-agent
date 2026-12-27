"""Storage layer for PostgreSQL (structured schedule/calls) and MongoDB (logs).

Works completely offline via ``InMemoryStore`` when Docker or DB drivers are
not configured. When ``POSTGRES_URL`` / ``MONGO_URL`` are set and the optional
drivers (``psycopg``/``psycopg2``, ``pymongo``) are installed, real adapters are
used with the exact same interface and SQL/filter constants.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .schedule import SLOTS, TECHS, WAITLIST, mock_bookings

# --- Shared SQL & MongoDB query definitions ---------------------------------

SCHEDULE_SQL = """
SELECT technician, visit_date, slot, customer, status
FROM schedule
WHERE visit_date = %s
ORDER BY technician, slot
""".strip()

INSERT_CALL_RESPONSE_SQL = """
INSERT INTO call_responses (visit_id, answered, key_pressed)
VALUES (%s, %s, %s)
""".strip()

CANCEL_VISIT_SQL = """
UPDATE visits
SET status = 'cancelled'
WHERE customer_id = (SELECT id FROM customers WHERE name = %s)
  AND visit_date = %s
  AND status <> 'cancelled'
""".strip()

BOOK_VISIT_SQL = """
INSERT INTO visits (customer_id, visit_date, slot, technician_id, status)
VALUES (
    (SELECT id FROM customers WHERE name = %s),
    %s,
    %s,
    (SELECT id FROM technicians WHERE name = %s),
    'scheduled'
)
""".strip()

MONGO_HUMAN_CASES_QUERY: dict[str, Any] = {"action": "human"}


def tomorrow_iso() -> str:
    """Return tomorrow's date as YYYY-MM-DD."""
    return (date.today() + timedelta(days=1)).isoformat()


def human_cases_query(reason_contains: str | None = None) -> dict[str, Any]:
    """Build the MongoDB filter for cases escalated to a human."""
    query: dict[str, Any] = dict(MONGO_HUMAN_CASES_QUERY)
    if reason_contains:
        query["reason"] = {"$regex": reason_contains, "$options": "i"}
    return query


# --- In-memory fallback (used when Docker / DB drivers are unavailable) -----

class InMemoryStore:
    """Drop-in offline mirror of the Postgres schedule and Mongo call logs.

    Enforces the same ``one_booking_per_slot`` constraint as ``db/schema.sql``.
    """

    def __init__(self, visit_date: str | None = None, seed: bool = True) -> None:
        self.visit_date = visit_date or tomorrow_iso()
        self.visits: list[dict[str, Any]] = []
        self.call_responses: list[dict[str, Any]] = []
        self.waitlist: list[str] = list(WAITLIST) if seed else []
        self.call_logs: list[dict[str, Any]] = []
        self.do_not_call: set[str] = set()
        if seed:
            for (tech, slot), customer in mock_bookings().items():
                self.book_visit(customer=customer, technician=tech, slot=slot)

    def _active_booking(self, technician: str, slot: str, visit_date: str) -> dict[str, Any] | None:
        for row in self.visits:
            if (
                row["status"] != "cancelled"
                and row["technician"] == technician
                and row["slot"] == slot
                and row["visit_date"] == visit_date
            ):
                return row
        return None

    def get_schedule(self, visit_date: str | None = None) -> list[dict[str, Any]]:
        target = visit_date or self.visit_date
        rows = [
            dict(row)
            for row in self.visits
            if row["visit_date"] == target and row["status"] != "cancelled"
        ]
        rows.sort(key=lambda r: (r["technician"], SLOTS.index(r["slot"]) if r["slot"] in SLOTS else 99, r["slot"]))
        return rows

    def book_visit(
        self,
        customer: str,
        technician: str,
        slot: str,
        visit_date: str | None = None,
        status: str = "scheduled",
    ) -> dict[str, Any]:
        target = visit_date or self.visit_date
        if technician not in TECHS:
            raise ValueError(f"Unknown technician: {technician}")
        if slot not in SLOTS:
            raise ValueError(f"Unknown slot: {slot}")
        if self._active_booking(technician, slot, target) is not None:
            raise ValueError(f"Double booking blocked for {technician} {target} {slot}")
        row = {
            "id": len(self.visits) + 1,
            "customer": customer,
            "technician": technician,
            "visit_date": target,
            "slot": slot,
            "status": status,
        }
        self.visits.append(row)
        return dict(row)

    def cancel_visit(self, customer: str, visit_date: str | None = None) -> int:
        target = visit_date or self.visit_date
        cancelled = 0
        for row in self.visits:
            if row["customer"] == customer and row["visit_date"] == target and row["status"] != "cancelled":
                row["status"] = "cancelled"
                cancelled += 1
        return cancelled

    def visit_id(self, customer: str) -> int | None:
        return next((row["id"] for row in self.get_schedule() if row["customer"] == customer), None)

    def reschedule_visit(self, customer: str, slot: str) -> bool:
        rows = self.get_schedule()
        old = next((r for r in rows if r["customer"] == customer), None)
        if not old:
            return False
        occupied = {(r["technician"], r["slot"]) for r in rows if r["customer"] != customer}
        technician = next((t for t in TECHS if (t, slot) not in occupied), None)
        if technician is None:
            return False
        row = next(r for r in self.visits if r["id"] == old["id"])
        row.update(technician=technician, slot=slot)
        return True

    def fill_waitlist(self) -> list[str]:
        filled = []
        for slot in SLOTS:
            for technician in TECHS:
                if not self.waitlist:
                    return filled
                if not self._active_booking(technician, slot, self.visit_date):
                    customer = self.waitlist.pop(0)
                    self.book_visit(customer, technician, slot)
                    filled.append(f"{customer} -> {technician} {slot}")
        return filled

    def get_waitlist(self) -> list[str]:
        return list(self.waitlist)

    def is_do_not_call(self, customer: str) -> bool:
        return customer in self.do_not_call

    def set_do_not_call(self, customer: str) -> None:
        self.do_not_call.add(customer)

    def save_call_response(
        self,
        visit_id: int | None,
        answered: bool,
        key_pressed: str,
    ) -> dict[str, Any]:
        entry = {
            "id": len(self.call_responses) + 1,
            "visit_id": visit_id,
            "answered": bool(answered),
            "key_pressed": key_pressed,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self.call_responses.append(entry)
        return dict(entry)

    def log_event(self, event: dict[str, Any]) -> dict[str, Any]:
        doc = dict(event)
        doc.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        self.call_logs.append(doc)
        return dict(doc)

    def get_human_cases(self, reason_contains: str | None = None) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        needle = reason_contains.lower() if reason_contains else None
        for doc in self.call_logs:
            if doc.get("action") != "human":
                continue
            if needle and needle not in str(doc.get("reason", "")).lower():
                continue
            out.append(dict(doc))
        return out


# --- Real PostgreSQL & MongoDB adapters -------------------------------------

class PostgresStore:
    """Thin DB-API 2.0 adapter for PostgreSQL using ``db/schema.sql``."""

    def __init__(self, conn: Any) -> None:
        self.conn = conn

    def get_schedule(self, visit_date: str | None = None) -> list[dict[str, Any]]:
        target = visit_date or tomorrow_iso()
        with self.conn.cursor() as cur:
            cur.execute(SCHEDULE_SQL, (target,))
            cols = [desc[0] for desc in cur.description]
            return [dict(zip(cols, row)) for row in cur.fetchall()]

    def book_visit(
        self,
        customer: str,
        technician: str,
        slot: str,
        visit_date: str | None = None,
    ) -> None:
        target = visit_date or tomorrow_iso()
        with self.conn.cursor() as cur:
            cur.execute(BOOK_VISIT_SQL, (customer, target, slot, technician))
        self.conn.commit()

    def cancel_visit(self, customer: str, visit_date: str | None = None) -> int:
        target = visit_date or tomorrow_iso()
        with self.conn.cursor() as cur:
            cur.execute(CANCEL_VISIT_SQL, (customer, target))
            count = cur.rowcount
        self.conn.commit()
        return count

    def save_call_response(
        self,
        visit_id: int | None,
        answered: bool,
        key_pressed: str,
    ) -> None:
        with self.conn.cursor() as cur:
            cur.execute(INSERT_CALL_RESPONSE_SQL, (visit_id, bool(answered), key_pressed))
        self.conn.commit()

    def visit_id(self, customer: str) -> int | None:
        with self.conn.cursor() as cur:
            cur.execute("SELECT v.id FROM visits v JOIN customers c ON c.id = v.customer_id WHERE c.name = %s AND v.visit_date = %s AND v.status <> 'cancelled' ORDER BY v.id DESC LIMIT 1", (customer, tomorrow_iso()))
            row = cur.fetchone()
        return row[0] if row else None

    def reschedule_visit(self, customer: str, slot: str) -> bool:
        # Each attempt is atomic: a unique-index conflict rolls back the update,
        # leaving the customer's original booking in place.
        for technician in TECHS:
            try:
                with self.conn.cursor() as cur:
                    cur.execute("UPDATE visits SET slot = %s, technician_id = (SELECT id FROM technicians WHERE name = %s) WHERE id = (SELECT v.id FROM visits v JOIN customers c ON c.id = v.customer_id WHERE c.name = %s AND v.visit_date = %s AND v.status <> 'cancelled' ORDER BY v.id DESC LIMIT 1)", (slot, technician, customer, tomorrow_iso()))
                    changed = cur.rowcount
                self.conn.commit()
                return bool(changed)
            except Exception as error:
                self.conn.rollback()
                if getattr(error, "sqlstate", None) != "23505":
                    raise
        return False

    def fill_waitlist(self) -> list[str]:
        filled = []
        for slot in SLOTS:
            for technician in TECHS:
                try:
                    with self.conn.cursor() as cur:
                        cur.execute("SELECT w.id, c.name FROM waiting_list w JOIN customers c ON c.id = w.customer_id ORDER BY w.added_at, w.id LIMIT 1 FOR UPDATE OF w SKIP LOCKED")
                        row = cur.fetchone()
                        if not row:
                            self.conn.commit()
                            return filled
                        wait_id, customer = row
                        cur.execute(BOOK_VISIT_SQL, (customer, tomorrow_iso(), slot, technician))
                        cur.execute("DELETE FROM waiting_list WHERE id = %s", (wait_id,))
                    self.conn.commit()
                    filled.append(f"{customer} -> {technician} {slot}")
                except Exception as error:
                    self.conn.rollback()
                    if getattr(error, "sqlstate", None) != "23505":
                        raise
        return filled

    def get_waitlist(self) -> list[str]:
        with self.conn.cursor() as cur:
            cur.execute("SELECT c.name FROM waiting_list w JOIN customers c ON c.id = w.customer_id ORDER BY w.added_at, w.id")
            return [row[0] for row in cur.fetchall()]


    def is_do_not_call(self, customer: str) -> bool:
        with self.conn.cursor() as cur:
            cur.execute("SELECT do_not_call FROM customers WHERE name = %s", (customer,))
            row = cur.fetchone()
        return bool(row and row[0])

    def set_do_not_call(self, customer: str) -> None:
        with self.conn.cursor() as cur:
            cur.execute("UPDATE customers SET do_not_call = TRUE WHERE name = %s", (customer,))
        self.conn.commit()


class MongoLogStore:
    """Thin PyMongo collection adapter for call transcripts and human cases."""

    def __init__(self, collection: Any) -> None:
        self.collection = collection

    def log_event(self, event: dict[str, Any]) -> dict[str, Any]:
        doc = dict(event)
        doc.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        self.collection.insert_one(doc)
        return doc

    def get_human_cases(self, reason_contains: str | None = None) -> list[dict[str, Any]]:
        query = human_cases_query(reason_contains)
        return list(self.collection.find(query).sort("created_at", -1))


def build_storage(
    postgres_url: str | None = None,
    mongo_url: str | None = None,
    mongo_db: str | None = None,
) -> tuple[Any, Any]:
    """Return ``(schedule_store, log_store)``.

    Uses Postgres/MongoDB when URLs are provided and drivers are installed;
    otherwise falls back cleanly to a shared ``InMemoryStore``.
    """
    pg_url = postgres_url if postgres_url is not None else os.getenv("POSTGRES_URL")
    mg_url = mongo_url if mongo_url is not None else os.getenv("MONGO_URL")
    mg_db = mongo_db or os.getenv("MONGO_DB", "shramii")

    fallback = InMemoryStore()
    schedule_store: Any = fallback
    log_store: Any = fallback

    if pg_url:
        try:
            try:
                import psycopg  # type: ignore[import-not-found]
                conn = psycopg.connect(pg_url)
            except ImportError:
                import psycopg2  # type: ignore[import-not-found]
                conn = psycopg2.connect(pg_url)
            schedule_store = PostgresStore(conn)
        except Exception:
            raise RuntimeError("Could not connect to configured PostgreSQL") from None

    if mg_url:
        try:
            from pymongo import MongoClient  # type: ignore[import-not-found]
            client = MongoClient(mg_url, serverSelectionTimeoutMS=2000)
            client.admin.command("ping")
            log_store = MongoLogStore(client[mg_db]["call_logs"])
        except Exception:
            raise RuntimeError("Could not connect to configured MongoDB") from None

    return schedule_store, log_store
