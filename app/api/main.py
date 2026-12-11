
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
            "available_seats": event[5]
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