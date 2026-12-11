CREATE TABLE IF NOT EXISTS attendees (
    attendee_id SERIAL PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE IF NOT EXISTS events (
    event_id SERIAL PRIMARY KEY,
    event_name VARCHAR(150) NOT NULL,
    campus VARCHAR(50) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reservations (
    reservation_id SERIAL PRIMARY KEY,
    attendee_id INTEGER NOT NULL REFERENCES attendees(attendee_id),
    event_id INTEGER NOT NULL REFERENCES events(event_id),
    idempotency_key UUID NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed', 'rejected', 'unavailable', 'cancelled')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (attendee_id, event_id)
);

CREATE TABLE IF NOT EXISTS reservation_requests (
    request_id UUID PRIMARY KEY,
    idempotency_key UUID NOT NULL UNIQUE,
    attendee_id INTEGER NOT NULL,
    event_id INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed', 'rejected', 'unavailable')),
    reservation_id INTEGER REFERENCES reservations(reservation_id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Add-on 2: venue changes and background notifications.
-- Safe to run more than once. Also appended to schema.sql so a fresh
-- setup and an upgrade produce the same tables.

-- Current venue of each event. Capacity and campus are not touched.
ALTER TABLE events ADD COLUMN IF NOT EXISTS venue VARCHAR(150);
ALTER TABLE events ADD COLUMN IF NOT EXISTS venue_version INTEGER NOT NULL DEFAULT 0;

UPDATE events
SET venue = campus || ' - Original Room'
WHERE venue IS NULL;

-- One row per accepted venue change. change_id identifies the change;
-- version orders the changes of one event (1, 2, 3, ...).
CREATE TABLE IF NOT EXISTS venue_changes (
    change_id UUID PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events(event_id),
    version INTEGER NOT NULL,
    previous_venue VARCHAR(150) NOT NULL,
    new_venue VARCHAR(150) NOT NULL,
    recipient_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (event_id, version)
);

-- The recipient set frozen when the change was accepted, plus the
-- state of each notification task. This table is the durable source of
-- truth for "who must be told"; Redis is only the delivery channel.
CREATE TABLE IF NOT EXISTS venue_change_recipients (
    change_id UUID NOT NULL REFERENCES venue_changes(change_id),
    attendee_id INTEGER NOT NULL REFERENCES attendees(attendee_id),
    reservation_id INTEGER NOT NULL REFERENCES reservations(reservation_id),
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'delivered', 'failed')),
    enqueued_at TIMESTAMP,            -- NULL = not yet published to Redis
    attempts INTEGER NOT NULL DEFAULT 0,
    duplicate_tasks_suppressed INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (change_id, attendee_id)
);

-- Simulated delivery log: one row per SUCCESSFUL simulated delivery.
-- The UNIQUE constraint is what prevents a second successful delivery
-- for the same attendee and the same venue change.
CREATE TABLE IF NOT EXISTS notification_deliveries (
    delivery_id SERIAL PRIMARY KEY,
    change_id UUID NOT NULL REFERENCES venue_changes(change_id),
    attendee_id INTEGER NOT NULL REFERENCES attendees(attendee_id),
    event_id INTEGER NOT NULL REFERENCES events(event_id),
    venue_version INTEGER NOT NULL,
    message TEXT NOT NULL,
    delivered_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (change_id, attendee_id)
);

CREATE INDEX IF NOT EXISTS idx_vcr_unenqueued
    ON venue_change_recipients (status, enqueued_at);
