-- Tomorrow's schedule ordered by technician and slot.
SELECT technician, visit_date, slot, customer, status
FROM schedule
WHERE visit_date = CURRENT_DATE + 1
ORDER BY technician, slot;

-- Open slots tomorrow (fewer than 3 active bookings in that slot).
SELECT s.slot, 3 - COUNT(v.id) AS free_technicians
FROM (VALUES ('09-11'), ('11-13'), ('14-16'), ('16-18')) AS s(slot)
LEFT JOIN visits v
  ON v.slot = s.slot
 AND v.visit_date = CURRENT_DATE + 1
 AND v.status <> 'cancelled'
GROUP BY s.slot
ORDER BY s.slot;

-- Verify no double bookings (should always return 0 rows).
SELECT technician_id, visit_date, slot, COUNT(*) AS booking_count
FROM visits
WHERE status <> 'cancelled'
GROUP BY technician_id, visit_date, slot
HAVING COUNT(*) > 1;

-- MongoDB equivalent (collection: shramii.call_logs):
-- db.call_logs.find({ action: "human" }).sort({ created_at: -1 })
