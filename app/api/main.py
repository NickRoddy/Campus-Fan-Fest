
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from uuid import UUID, uuid4
from redis.exceptions import RedisError

from app.database.queries import get_event_availability
from app.database.reservations import (
    get_reservation_by_key,
    cancel_reservation
)
from app.messaging.reservation_queue import queue_reservation
from app.database.venue_changes import (
    change_venue,
    get_change_status,
    get_attendee_notifications,
    EventNotFound,
    VenueUnchanged,
)
from app.messaging.venue_notifications import publish_change


# Create the FastAPI application
app = FastAPI(title="Campus Fan Fest API")

# Configure static files and HTML templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


# Reservation request structure
class ReservationRequest(BaseModel):
    attendee_id: int = Field(gt=0)
    event_id: int = Field(gt=0)
    idempotency_key: UUID


# Home page
@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


# Health check endpoint
@app.get("/health")
def health():
    return {
        "message": "Campus Fan Fest API is running!"
    }


# Event availability endpoint
@app.get("/events")
def get_events():
    events = get_event_availability()

    return [
        {
            "event_id": event[0],
            "event_name": event[1],
            "campus": event[2],
            "capacity": event[3],
            "confirmed_reservations": event[4],
            "available_seats": event[5],
            "venue": event[6],
            "venue_version": event[7]
        }
        for event in events
    ]


# Reservation submission endpoint
@app.post("/reservations")
def submit_reservation(request: ReservationRequest):
    try:
        result = queue_reservation(
            attendee_id=request.attendee_id,
            event_id=request.event_id,
            idempotency_key=request.idempotency_key
        )

        return result

    except RedisError:
        raise HTTPException(
            status_code=503,
            detail="Reservation service is temporarily unavailable."
        )


# Reservation status endpoint
@app.get("/reservations/{idempotency_key}")
def check_reservation_status(idempotency_key: UUID):
    reservation = get_reservation_by_key(idempotency_key)

    if reservation is None:
        raise HTTPException(
            status_code=404,
            detail="Reservation request not found."
        )

    return reservation

from uuid import uuid4


@app.post("/reservations/{reservation_id}/cancel")
def submit_cancellation(reservation_id: int):
    if reservation_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="Invalid reservation ID."
        )

    result = cancel_reservation(
        reservation_id=reservation_id,
        request_id=uuid4()
    )

    if result["status"] == "not_found":
        raise HTTPException(
            status_code=404,
            detail="Reservation not found. No seats were changed."
        )

    if result["status"] == "not_confirmed":
        raise HTTPException(
            status_code=409,
            detail="This reservation is not confirmed and cannot be cancelled."
        )

    if result["status"] == "already_cancelled":
        return {
            "reservation_id": reservation_id,
            "status": "already_cancelled",
            "message": "This reservation was already cancelled. No additional seat was returned."
        }

    return {
        "reservation_id": reservation_id,
        "status": "cancelled",
        "message": "Cancellation completed successfully. The seat is available again."
    }


# ---------------------------------------------------------------------------
# Venue changes (Add-on 2)
# ---------------------------------------------------------------------------
class VenueChangeRequest(BaseModel):
    new_venue: str = Field(min_length=1, max_length=150)


@app.post("/events/{event_id}/venue", status_code=202)
def submit_venue_change(event_id: int, request: VenueChangeRequest):
    if event_id <= 0:
        raise HTTPException(status_code=400, detail="Invalid event ID.")

    new_venue = request.new_venue.strip()
    if not new_venue:
        raise HTTPException(status_code=400, detail="Venue cannot be blank.")

    # Step 1: record the change and freeze the recipient set (one PostgreSQL
    # transaction). After this returns, the change is durable.
    try:
        change = change_venue(event_id, new_venue)
    except EventNotFound:
        raise HTTPException(status_code=404, detail="Event not found.")
    except VenueUnchanged:
        raise HTTPException(
            status_code=409,
            detail="The event is already at that venue. No change recorded."
        )

    # Step 2: hand the work to Redis. The organizer does NOT wait for any
    # delivery. If Redis is down the change stays recorded and the
    # notification process republishes the work when it can.
    try:
        change["queued_for_delivery"] = publish_change(change["change_id"])
        change["notification_work"] = "queued"
    except RedisError:
        change["queued_for_delivery"] = 0
        change["notification_work"] = (
            "recorded_but_not_queued: Redis unavailable; the notification "
            "process will publish it during recovery"
        )

    return change


@app.get("/venue-changes/{change_id}")
def venue_change_status(change_id: UUID):
    status = get_change_status(str(change_id))
    if status is None:
        raise HTTPException(status_code=404, detail="Venue change not found.")
    return status


@app.get("/attendees/{attendee_id}/notifications")
def attendee_notifications(attendee_id: int):
    return get_attendee_notifications(attendee_id)
