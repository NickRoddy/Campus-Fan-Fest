-- =====================================================
-- CAMPUS FAN FEST - MILESTONE 2 SQL QUERIES
-- Requirements 5 and 7: Query Processing and Fragmentation
-- =====================================================


-- -----------------------------------------------------
-- 1. FILTERING + JOIN
-- Show confirmed reservations for North Campus events.
-- -----------------------------------------------------

SELECT
    a.attendee_id,
    a.full_name,
    a.email,
    e.event_name,
    e.campus,
    r.reservation_id,
    r.status
FROM attendees a
JOIN reservations r
    ON a.attendee_id = r.attendee_id
JOIN events e
    ON r.event_id = e.event_id
WHERE e.campus = 'North Campus'
  AND r.status = 'confirmed';


-- -----------------------------------------------------
-- 2. AGGREGATE REPORT
-- Show confirmed reservations and remaining seats
-- for each event.
-- -----------------------------------------------------

SELECT
    e.event_id,
    e.event_name,
    e.campus,
    e.capacity,
    COUNT(r.reservation_id) AS confirmed_reservations,
    e.capacity - COUNT(r.reservation_id) AS remaining_seats
FROM events e
LEFT JOIN reservations r
    ON e.event_id = r.event_id
   AND r.status = 'confirmed'
GROUP BY
    e.event_id,
    e.event_name,
    e.campus,
    e.capacity
ORDER BY e.campus, e.event_name;


-- -----------------------------------------------------
-- 3. CREATE HORIZONTAL FRAGMENTS
-- These are logical views on the same PostgreSQL server.
-- -----------------------------------------------------

-- North Campus fragment
CREATE OR REPLACE VIEW events_north AS
SELECT *
FROM events
WHERE campus = 'North Campus';

-- South Campus fragment
CREATE OR REPLACE VIEW events_south AS
SELECT *
FROM events
WHERE campus = 'South Campus';

-- Test Campus fragment
CREATE OR REPLACE VIEW events_test AS
SELECT *
FROM events
WHERE campus = 'Test Campus';

-- Reconstruct all campus fragments
CREATE OR REPLACE VIEW all_campus_events AS
SELECT * FROM events_north
UNION ALL
SELECT * FROM events_south
UNION ALL
SELECT * FROM events_test;

-- Verify no overlapping event IDs
SELECT event_id FROM events_north
INTERSECT
SELECT event_id FROM events_south;

-- Check North vs Test
SELECT event_id FROM events_north
INTERSECT
SELECT event_id FROM events_test;

-- Check South vs Test
SELECT event_id FROM events_south
INTERSECT
SELECT event_id FROM events_test;

-- Verify every event is reconstructed
SELECT event_id FROM events
EXCEPT
SELECT event_id FROM all_campus_events;