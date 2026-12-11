ALTER TABLE reservations
DROP CONSTRAINT IF EXISTS reservations_status_check;

ALTER TABLE reservations
ADD CONSTRAINT reservations_status_check
CHECK (
    status IN (
        'pending',
        'confirmed',
        'rejected',
        'unavailable',
        'cancelled'
    )
);

CREATE TABLE IF NOT EXISTS cancellation_requests (
    request_id UUID PRIMARY KEY,
    requested_reservation_id INTEGER NOT NULL,
    reservation_id INTEGER REFERENCES reservations(reservation_id),
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);