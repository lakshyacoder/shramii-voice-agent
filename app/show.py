"""Print the persisted schedule and a sample of call logs."""
from pprint import pprint

from .storage import build_storage


def main():
    schedule, logs = build_storage()
    day = logs.collection.find_one({"action": "day_completed"}, sort=[("created_at", -1)])
    if day:
        from psycopg import sql
        with schedule.conn.cursor() as cur:
            cur.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(day["schema"])))
    print("Schedule by technician:")
    for row in schedule.get_schedule():
        print(f"{row['technician']}: {row['slot']} {row['customer']}")
    print("Human cases:")
    for case in logs.get_human_cases():
        print(f"{case['customer']}: {case['reason']}")
    print("One saved document:")
    doc = logs.collection.find_one({"customer": {"$in": ["C1", "C2"]},
                                    "transcript": {"$regex": "Agent:.*Customer:", "$options": "s"},
                                    "extracted": {"$type": "object"}}, {"_id": 0},
                                   sort=[("created_at", -1)])
    pprint(doc if doc else "No saved document with transcript and extracted JSON yet.")


if __name__ == "__main__":
    main()
