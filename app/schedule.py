SLOTS = ["09-11", "11-13", "14-16", "16-18"]
TECHS = ["Ravi", "Imran", "Suresh"]
WAITLIST = ["W1", "W2", "W3", "W4"]

def mock_bookings():
    """10 visits: {(technician, slot): customer}. 09-11 is full."""
    keys = [(t, s) for s in SLOTS for t in TECHS][:10]
    return {k: f"C{i}" for i, k in enumerate(keys, 1)}

def open_slots(bookings):
    return [s for s in SLOTS if any((t, s) not in bookings for t in TECHS)]

def book(bookings, slot, customer):
    for t in TECHS:
        if (t, slot) not in bookings:
            bookings[(t, slot)] = customer
            return t
    return None

def release(bookings, customer):
    for key, who in list(bookings.items()):
        if who == customer:
            del bookings[key]

def fill_from_waitlist(bookings, waitlist):
    log = []
    for slot in SLOTS:
        while waitlist:
            tech = book(bookings, slot, waitlist[0])
            if not tech:
                break
            log.append(f"{waitlist.pop(0)} -> {tech} {slot}: next on waiting list")
    return log
