CREATE TABLE customers (id SERIAL PRIMARY KEY, name TEXT NOT NULL, phone TEXT UNIQUE NOT NULL, do_not_call BOOLEAN DEFAULT FALSE);
CREATE TABLE technicians (id SERIAL PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE visits (id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers, visit_date DATE, slot TEXT, technician_id INT REFERENCES technicians, status TEXT NOT NULL);
CREATE TABLE waiting_list (id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers, preferred_slot TEXT, added_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE call_responses (id SERIAL PRIMARY KEY, visit_id INT REFERENCES visits, answered BOOLEAN, key_pressed TEXT, created_at TIMESTAMPTZ DEFAULT now());
CREATE UNIQUE INDEX one_booking_per_slot ON visits (technician_id, visit_date, slot) WHERE status <> 'cancelled';
CREATE VIEW schedule AS SELECT t.name technician, v.visit_date, v.slot, c.name customer, v.status
  FROM visits v JOIN technicians t ON t.id=v.technician_id JOIN customers c ON c.id=v.customer_id
  WHERE v.status <> 'cancelled';
-- SELECT * FROM schedule WHERE visit_date = CURRENT_DATE + 1 ORDER BY technician, slot;
