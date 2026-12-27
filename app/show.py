"""Print the persisted schedule and a sample of call logs."""
from pprint import pprint

from .storage import build_storage


def main():
    schedule, logs = build_storage()
    print("Schedule by technician:")
    for row in schedule.get_schedule():
        print(f"{row['technician']}: {row['slot']} {row['customer']}")
    print("Human cases:")
    for case in logs.get_human_cases():
        print(f"{case['customer']}: {case['reason']}")
    print("One saved document:")
    pprint(logs.collection.find_one({}, {"_id": 0}))


if __name__ == "__main__":
    main()
