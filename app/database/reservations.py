

from app.database.db import get_connection


def create_reservation(attendee_id, event_id, idempotency_key):
    with get_connection() as connection:
        with connection.cursor() as cursor:

            # 1. Lock the event
            cursor.execute(
                """
                SELECT capacity
                FROM events
                WHERE event_id = %s
                FOR UPDATE;
                """,
                (event_id,)
            )

            event = cursor.fetchone()

            if event is None:
                return "unavailable"

            capacity = event[0]

            # Check whether attendee exists
            cursor.execute(
                """
                SELECT attendee_id
                FROM attendees
                WHERE attendee_id = %s;
                """,
                (attendee_id,)
            )

            attendee = cursor.fetchone()

            if attendee is None:
                return "rejected"

            # 2. Check idempotency key
            cursor.execute(
                """
                SELECT reservation_id, attendee_id, event_id, status
                FROM reservations
                WHERE idempotency_key = %s;
                """,
                (idempotency_key,)
            )

            existing_request = cursor.fetchone()

            if existing_request is not None:
                if (existing_request[1] == attendee_id
                        and existing_request[2] == event_id):
                    return existing_request[3]
                else:
                    return "rejected"

            # 3. Count confirmed reservations
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM reservations
                WHERE event_id = %s
                  AND status = 'confirmed';
                """,
                (event_id,)
            )

            confirmed_reservations = cursor.fetchone()[0]

            # 4. Check capacity
            if confirmed_reservations >= capacity:
                return "unavailable"

            # 5. Check for duplicate attendee/event
            cursor.execute(
                """
                SELECT reservation_id, status
                FROM reservations
                WHERE attendee_id = %s
                  AND event_id = %s;
                """,
                (attendee_id, event_id)
            )

            existing_reservation = cursor.fetchone()

            if existing_reservation is not None:
                return "rejected"

            # 6. Insert reservation
            cursor.execute(
                """
                INSERT INTO reservations (
                    attendee_id,
                    event_id,
                    idempotency_key,
                    status
                )
                VALUES (%s, %s, %s, 'confirmed')
                RETURNING reservation_id;
                """,
                (attendee_id, event_id, idempotency_key)
            )

            reservation = cursor.fetchone()

            return reservation[0]



def get_reservation_by_key(idempotency_key):
    query = """
        SELECT
            request_id,
            attendee_id,
            event_id,
            reservation_id,
            status
        FROM reservation_requests
        WHERE idempotency_key = %s;
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (idempotency_key,))
            request = cursor.fetchone()

            if request is None:
                return None

            return {
                "request_id": str(request[0]),
                "attendee_id": request[1],
                "event_id": request[2],
                "reservation_id": request[3],
                "status": request[4]
            }



def update_reservation_request(request_id, status):
    query = """
        UPDATE reservation_requests
        SET
            status = %s,
            reservation_id = (
                SELECT reservation_id
                FROM reservations
                WHERE idempotency_key = reservation_requests.idempotency_key
            ),
            updated_at = CURRENT_TIMESTAMP
        WHERE request_id = %s;
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (status, request_id))

def cancel_reservation(reservation_id, request_id):
    with get_connection() as connection:
        with connection.cursor() as cursor:

            # Find the event associated with this reservation.
            cursor.execute(
                """
                SELECT event_id
                FROM reservations
                WHERE reservation_id = %s;
                """,
                (reservation_id,)
            )

            reservation = cursor.fetchone()

            if reservation is None:
                cursor.execute(
                    """
                    INSERT INTO cancellation_requests (
                        request_id,
                        requested_reservation_id,
                        reservation_id,
                        status
                    )
                    VALUES (%s, %s, NULL, 'not_found');
                    """,
                    (request_id, reservation_id)
                )
                return {
                    "status": "not_found",
                    "reservation_id": reservation_id
                }

            event_id = reservation[0]

            # Use the same event lock as reservation creation.
            # This prevents cancellation and new reservations from
            # changing availability inconsistently.
            cursor.execute(
                """
                SELECT event_id
                FROM events
                WHERE event_id = %s
                FOR UPDATE;
                """,
                (event_id,)
            )

            # Lock and inspect the reservation.
            cursor.execute(
                """
                SELECT status
                FROM reservations
                WHERE reservation_id = %s
                FOR UPDATE;
                """,
                (reservation_id,)
            )

            current_status = cursor.fetchone()[0]

            if current_status == "cancelled":
                result = "already_cancelled"

            elif current_status != "confirmed":
                result = "not_confirmed"

            else:
                cursor.execute(
                    """
                    UPDATE reservations
                    SET status = 'cancelled'
                    WHERE reservation_id = %s
                      AND status = 'confirmed';
                    """,
                    (reservation_id,)
                )

                result = "cancelled"

            # Record the outcome in the same transaction.
            cursor.execute(
                """
                INSERT INTO cancellation_requests (
                    request_id,
                    requested_reservation_id,
                    reservation_id,
                    status
                )
                VALUES (%s, %s, %s, %s);
                """,
                (request_id, reservation_id, reservation_id, result)
            )

            return {
                "status": result,
                "reservation_id": reservation_id
            }
