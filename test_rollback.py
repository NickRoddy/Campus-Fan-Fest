from app.database.db import get_connection

print("Starting rollback test...")

try:
    with get_connection() as connection:
        with connection.cursor() as cursor:

            # Insert a test reservation
            cursor.execute(
                """
                INSERT INTO reservations (
                    attendee_id,
                    event_id,
                    idempotency_key,
                    status
                )
                VALUES (2, 2, gen_random_uuid(), 'confirmed')
                RETURNING reservation_id;
                """
            )

            reservation = cursor.fetchone()
            print("Temporary reservation ID:", reservation[0])

            # Deliberately trigger an error
            raise Exception("Testing transaction rollback!")

except Exception as error:
    print("Transaction failed:", error)

print("Rollback test complete.")