from .graph import agent
from .schedule import mock_bookings, fill_from_waitlist, WAITLIST

CASES = [("1 presses 7", True, "7", ""), ("2 no answer", False, "", ""),
         ("3 not home", True, "1", "Actually, I will not be home"),
         ("4 vague", True, "1", "Come sometime after lunch, maybe"),
         ("5 full slot", True, "3", "09-11 please"),
         ("6 burning", True, "1", "There is a burning smell"),
         ("7 cost", True, "1", "How much will the repair cost?"),
         ("8 stop", True, "1", "Do not call me again")]

def run(answered, key, reply, bookings=None, customer="C4"):
    return agent.invoke({"customer": customer, "answered": answered, "key": key, "reply": reply,
                         "bookings": mock_bookings() if bookings is None else bookings})

if __name__ == "__main__":
    for name, *args in CASES:
        r = run(*args)
        print(f"{name}: {r['action']} | {r['reason']} | {r['message']}")
    b = mock_bookings()
    run(True, "2", "", b)
    print(*fill_from_waitlist(b, list(WAITLIST)), sep="\n")
