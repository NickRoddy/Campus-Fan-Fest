-- Generate 10,000 fictional attendees
INSERT INTO attendees (full_name, email)
SELECT
    'Test Attendee ' || n,
    'testattendee' || n || '@example.com'
FROM generate_series(1, 10000) AS n
ON CONFLICT (email) DO NOTHING;

-- Generate 10,000 fictional reservation records
-- These are inserted as rejected records so they do
-- not consume event capacity or create confirmed seats.
INSERT INTO reservations (
    attendee_id,
    event_id,
    idempotency_key,
    status
)
SELECT
    a.attendee_id,
    1,
    gen_random_uuid(),
    'rejected'
FROM attendees a
WHERE a.email LIKE 'testattendee%@example.com'
ON CONFLICT DO NOTHING;