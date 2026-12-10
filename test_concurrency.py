import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from app.database.reservations import create_reservation

start_barrier = Barrier(2)
def reserve_seat(attendee_id):
    start_barrier.wait()
    return create_reservation(
        attendee_id=attendee_id,
        event_id=4,
        idempotency_key=uuid.uuid4()
    )

print("Starting concurrency test...")

with ThreadPoolExecutor(max_workers=2) as executor:
    future1 = executor.submit(reserve_seat, 1)
    future2 = executor.submit(reserve_seat, 2)

    result1 = future1.result()
    result2 = future2.result()

print("Alex's result:", result1)
print("Jordan's result:", result2)
