-- Campus Fan Fest initial demonstration data
-- Safe to run more than once.

INSERT INTO events (event_name, campus, capacity)
SELECT seed.event_name, seed.campus, seed.capacity
FROM (VALUES
    ('San Francisco 49ers Fan Watch Party', 'North Campus', 49),
    ('Miami Heat Fan Watch Party', 'South Campus', 30),
    ('WWE History Night: Ric Flair Career Discussion', 'North Campus', 16)
) AS seed(event_name, campus, capacity)
WHERE NOT EXISTS (
    SELECT 1
    FROM events existing
    WHERE existing.event_name = seed.event_name
      AND existing.campus = seed.campus
);

INSERT INTO attendees (full_name, email)
VALUES
    ('Alex Morgan', 'alex.morgan@example.com'),
    ('Jordan Taylor', 'jordan.taylor@example.com'),
    ('Casey Smith', 'casey.smith@example.com'),
    ('Riley Johnson', 'riley.johnson@example.com'),
    ('Cameron Brown', 'cameron.brown@example.com'),
    ('Morgan Davis', 'morgan.davis@example.com'),
    ('Jamie Wilson', 'jamie.wilson@example.com'),
    ('Avery Garcia', 'avery.garcia@example.com'),
    ('Taylor Martinez', 'taylor.martinez@example.com'),
    ('Drew Anderson', 'drew.anderson@example.com'),
    ('Quinn Thomas', 'quinn.thomas@example.com'),
    ('Reese Jackson', 'reese.jackson@example.com'),
    ('Skyler White', 'skyler.white@example.com'),
    ('Parker Harris', 'parker.harris@example.com'),
    ('Rowan Martin', 'rowan.martin@example.com'),
    ('Emerson Thompson', 'emerson.thompson@example.com'),
    ('Finley Moore', 'finley.moore@example.com'),
    ('Dakota Clark', 'dakota.clark@example.com'),
    ('Hayden Lewis', 'hayden.lewis@example.com'),
    ('Payton Walker', 'payton.walker@example.com')
ON CONFLICT (email) DO NOTHING;

-- Events inserted after the venue migration still need a starting venue.
UPDATE events
SET venue = campus || ' - Original Room'
WHERE venue IS NULL;
