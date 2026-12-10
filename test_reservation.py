import uuid
from app.database.reservations import create_reservation

print("Testing invalid attendee...")

result = create_reservation(
    attendee_id=9999,
    event_id=2,
    idempotency_key=uuid.uuid4()
)

print("Reservation result:", result)