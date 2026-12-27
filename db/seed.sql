-- Mock seed data matching app/schedule.py (10 visits, 3 technicians, 4 waiting list).
INSERT INTO technicians (name) VALUES ('Ravi'), ('Imran'), ('Suresh')
ON CONFLICT DO NOTHING;

INSERT INTO customers (name, phone, do_not_call) VALUES
  ('C1', '+910000000001', FALSE),
  ('C2', '+910000000002', FALSE),
  ('C3', '+910000000003', FALSE),
  ('C4', '+910000000004', FALSE),
  ('C5', '+910000000005', FALSE),
  ('C6', '+910000000006', FALSE),
  ('C7', '+910000000007', FALSE),
  ('C8', '+910000000008', FALSE),
  ('C9', '+910000000009', FALSE),
  ('C10', '+910000000010', FALSE),
  ('W1', '+910000000011', FALSE),
  ('W2', '+910000000012', FALSE),
  ('W3', '+910000000013', FALSE),
  ('W4', '+910000000014', FALSE)
ON CONFLICT (phone) DO NOTHING;

-- 10 visits for tomorrow: 09-11, 11-13, 14-16 are full; Ravi has 16-18.
INSERT INTO visits (customer_id, visit_date, slot, technician_id, status)
SELECT c.id, CURRENT_DATE + 1, v.slot, t.id, 'scheduled'
FROM (VALUES
  ('C1', 'Ravi',   '09-11'),
  ('C2', 'Imran',  '09-11'),
  ('C3', 'Suresh', '09-11'),
  ('C4', 'Ravi',   '11-13'),
  ('C5', 'Imran',  '11-13'),
  ('C6', 'Suresh', '11-13'),
  ('C7', 'Ravi',   '14-16'),
  ('C8', 'Imran',  '14-16'),
  ('C9', 'Suresh', '14-16'),
  ('C10', 'Ravi',  '16-18')
) AS v(customer_name, tech_name, slot)
JOIN customers c ON c.name = v.customer_name
JOIN technicians t ON t.name = v.tech_name
WHERE NOT EXISTS (
  SELECT 1 FROM visits existing
  WHERE existing.visit_date = CURRENT_DATE + 1
    AND existing.slot = v.slot
    AND existing.technician_id = t.id
    AND existing.status <> 'cancelled'
);

INSERT INTO waiting_list (customer_id, preferred_slot)
SELECT c.id, w.preferred_slot
FROM (VALUES
  ('W1', '09-11'),
  ('W2', '11-13'),
  ('W3', '14-16'),
  ('W4', '16-18')
) AS w(customer_name, preferred_slot)
JOIN customers c ON c.name = w.customer_name
WHERE NOT EXISTS (
  SELECT 1 FROM waiting_list existing
  WHERE existing.customer_id = c.id
);
