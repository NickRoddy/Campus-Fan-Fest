-- Record dataset size
SELECT
    (SELECT COUNT(*) FROM attendees) AS total_attendees,
    (SELECT COUNT(*) FROM reservations) AS total_reservations;

-- Update statistics
ANALYZE reservations;

-- BEFORE INDEX
EXPLAIN ANALYZE
SELECT *
FROM reservations
WHERE event_id = 2;

-- Create index on event_id
CREATE INDEX IF NOT EXISTS idx_reservations_event_id
ON reservations(event_id);

ANALYZE reservations;

-- AFTER INDEX
EXPLAIN ANALYZE
SELECT *
FROM reservations
WHERE event_id = 2;

-- Verify index
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'reservations'
AND indexname = 'idx_reservations_event_id';