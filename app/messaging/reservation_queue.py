
import json
import uuid

from app.database.db import get_connection
from app.messaging.redis_client import redis_client


RESERVATION_STREAM = "reservations"


def queue_reservation(attendee_id, event_id, idempotency_key):
    request_id = uuid.uuid4()

    # 1. Record the request in PostgreSQL
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO reservation_requests (
                    request_id,
                    idempotency_key,
                    attendee_id,
                    event_id,
                    status
                )
                VALUES (%s, %s, %s, %s, 'pending')
                ON CONFLICT (idempotency_key) DO NOTHING
                RETURNING request_id;
                """,
                (request_id, idempotency_key, attendee_id, event_id)
            )

            new_request = cursor.fetchone()

            # 2. Check whether this request already exists
            if new_request is None:
                cursor.execute(
                    """
                    SELECT request_id, attendee_id, event_id, status
                    FROM reservation_requests
                    WHERE idempotency_key = %s;
                    """,
                    (idempotency_key,)
                )

                existing_request = cursor.fetchone()

                if (existing_request[1] != attendee_id
                        or existing_request[2] != event_id):
                    return {
                        "status": "rejected",
                        "message": "Idempotency key belongs to another request."
                    }

                return {
                    "request_id": str(existing_request[0]),
                    "status": existing_request[3]
                }

    # 3. Build the Redis message
    message = {
        "request_id": str(request_id),
        "attendee_id": str(attendee_id),
        "event_id": str(event_id),
        "idempotency_key": str(idempotency_key)
    }

    # 4. Send the request to Redis
    redis_message_id = redis_client.xadd(
        RESERVATION_STREAM,
        {
            "payload": json.dumps(message)
        }
    )

    return {
        "request_id": str(request_id),
        "redis_message_id": redis_message_id,
        "status": "pending"
    }
