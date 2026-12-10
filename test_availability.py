from app.database.queries import get_event_availability

events = get_event_availability()

for event in events:
    print(f"Event ID: {event[0]}")
    print(f"Event: {event[1]}")
    print(f"Campus: {event[2]}")
    print(f"Capacity: {event[3]}")
    print(f"Confirmed Reservations: {event[4]}")
    print(f"Available Seats: {event[5]}")
    print("-" * 40)