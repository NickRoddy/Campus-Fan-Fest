# Campus Fan Fest

**Your campus. Your team. Your game day.**

Campus Fan Fest is a distributed event reservation system built with Python, FastAPI, Redis, and PostgreSQL. It allows attendees to view campus events, request reservations, and check reservation status.

## 1. Technologies Used

| Technology | Purpose |
|---|---|
| Python 3.13.1 | Main programming language |
| FastAPI | Backend API |
| Uvicorn | Runs the FastAPI application |
| PostgreSQL 17 | Stores persistent application data |
| Redis 7 | Handles reservation messages using Redis Streams |
| Docker Desktop | Runs PostgreSQL and Redis containers |
| HTML, CSS, JavaScript | Provides the web interface |

## 2. System Components

- **Web Client:** Allows attendees to view events, request reservations, and check their status.
- **FastAPI:** Receives requests, validates input, and communicates with PostgreSQL and Redis.
- **Redis:** Queues reservation requests for processing.
- **Reservation Processor:** Independently processes queued reservation requests.
- **PostgreSQL:** Stores attendees, events, reservations, and reservation request records.

## 3. Prerequisites

Install the following before running the application:

- Python 3.13 or later
- Docker Desktop
- Git
- Visual Studio Code (recommended)

Docker Desktop must be running before starting the database and Redis containers.

## 4. Environment Configuration

The application uses environment variables to configure database access.

Create a `.env` file in the project root directory.

Add the following configuration, replacing the placeholder with your own PostgreSQL password:

```env
POSTGRES_PASSWORD=your_password_here
```

Do not commit the `.env` file to the Git repository. It contains sensitive configuration information.

## 5. Start PostgreSQL and Redis

Make sure Docker Desktop is running.

Open PowerShell in the project directory and execute:

```powershell
docker compose up -d
```

This starts the PostgreSQL and Redis containers in the background.

The configured services are:

| Service | Container | Host Port |
|---|---|---:|
| PostgreSQL | campus_postgres | 5434 |
| Redis | campus_redis | 6380 |

Check container status:

```powershell
docker compose ps
```

Both services should eventually report as healthy.

To view container logs:

```powershell
docker compose logs
```

## 6. Install Python Dependencies

Create and activate a Python virtual environment:

```powershell
python -m venv venv
```

```powershell
.\venv\Scripts\Activate.ps1
```

Install the project dependencies:

```powershell
pip install -r requirements.txt
```

If PowerShell blocks virtual environment activation, use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again.

## 7. Run the Application

The application requires three running components: PostgreSQL and Redis through Docker, the FastAPI application, and the reservation processor.

### 7.1 Start the FastAPI Application

Open a PowerShell terminal in the project directory.

Activate the virtual environment if it is not already active:

```powershell
.\venv\Scripts\Activate.ps1
```

Start the API:

```powershell
python -m uvicorn app.api.main:app --reload --port 8000
```

The API will be available at:

- Web Interface: http://127.0.0.1:8000/
- API Documentation: http://127.0.0.1:8000/docs
- Health Check: http://127.0.0.1:8000/health

### 7.2 Start the Reservation Processor

Open a second PowerShell terminal in the project directory.

Activate the virtual environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Start the reservation processor:

```powershell
python -m app.processor.worker
```

The processor listens for reservation messages from the Redis stream and processes them using PostgreSQL.

Keep both the API and processor running while testing reservations.

### 7.3 Test the Application

1. Open http://127.0.0.1:8000/ in a browser.
2. View the available campus events.
3. Enter an attendee ID and event ID.
4. Submit a reservation.
5. Check the reservation status using the reservation key.
6. Verify the result in PostgreSQL.

The API documentation at http://127.0.0.1:8000/docs can also be used to test the API endpoints.

## 8. Stop the Application

To stop the application safely:

1. In the API terminal, press `CTRL + C`.
2. In the processor terminal, press `CTRL + C`.
3. In PowerShell, stop the Docker services:

```powershell
docker compose stop
```

This stops PostgreSQL and Redis without deleting their persistent data.

To start the containers again:

```powershell
docker compose start
```

To completely remove the containers and associated network while preserving named volumes:

```powershell
docker compose down
```

**Important:** Do not use `docker compose down -v` unless you intentionally want to delete the PostgreSQL and Redis persistent volumes.

## 9. Persistent Storage

The application uses Docker named volumes to preserve data:

- `postgres_data`: Stores PostgreSQL database files.
- `redis_data`: Stores Redis data, including its append-only persistence file.

PostgreSQL stores the authoritative attendee, event, reservation, and request records. Redis stores reservation messages and uses append-only persistence to help preserve its data across restarts.

Stopping containers does not automatically delete these volumes.

## 10. Project Structure

```text
Campus-Fan-Fest/
│
├── app/
│   ├── api/
│   ├── database/
│   ├── messaging/
│   ├── notifier/
│   └── processor/
│
├── docs/
│   └── architecture.md
│
├── tests/
│
├── test_availability.py
├── test_concurrency.py
├── test_db.py
├── test_reservation.py
├── test_rollback.py
│
├── requirements.txt
├── docker-compose.yml
├── .env
├── .gitignore
└── README.md
```

The `app` directory contains the application source code. The `docs` directory contains project documentation. The `tests` directory and root-level test scripts contain testing resources.

## Milestone 2 — Testing

Milestone 2 focused on testing the reliability and correctness of the Campus Fan Fest reservation system.

### Testing Completed

- **Concurrency control:** Tested 20 overlapping reservation requests against an event with 5 available seats. Exactly 5 reservations were confirmed, preventing overbooking.
- **Duplicate prevention:** Tested idempotency keys and database constraints to prevent duplicate reservations.
- **Transaction integrity:** Tested transaction rollback and commit behavior.
- **Invalid requests:** Tested invalid attendee IDs, event IDs, and malformed requests.
- **Query processing:** Tested filtering, joins, aggregate queries, and database views.
- **Data fragmentation:** Created and verified North Campus, South Campus, and Test Campus views.
- **Index testing:** Compared query execution plans before and after adding an index.
- **Processor recovery:** Tested recovery of queued Redis Stream messages after processor downtime.

### Documentation

Additional Milestone 2 reports and SQL scripts are available in the `docs/` directory:

- `milestone2_test_report.md`
- `milestone2_recovery_report.md`
- `milestone2_queries.sql`
- `milestone2_index_report.md`
- `milestone2_query_report.md`

## Fresh Installation and Demonstration Data

For a fresh installation, copy `.env.example` to `.env` and replace the PostgreSQL password placeholder.

Start the services:

```powershell
docker compose up -d
```

Install dependencies and initialize the database:

```powershell
pip install -r requirements.txt
python -m app.database.init_db
```

Load the fictional demonstration events and 20 attendees:

```powershell
Get-Content app\database\seed.sql -Raw | docker exec -i campus_postgres psql -U campus_admin -d campus_fanfest
```

Database IDs are assigned automatically. Query the database for current attendee and event IDs.

## Milestone 3 Documentation

Milestone 3 tested Redis replication and reservation processor incident recovery.

See:
- `docs/milestone3_replication_report.md`
- `docs/milestone3_incident_recovery_report.md`
- `docs/milestone3_setup_and_recovery.md`

The replication experiment did not demonstrate automatic failover. The incident recovery experiment verified replay for a message assigned to the same consumer; automatic reassignment from another failed consumer is not implemented.

## Destructive Reset

**WARNING: This deletes the PostgreSQL and Redis named volumes and all stored data.**

Stop the API and processor, then run:

```powershell
docker compose down -v
docker compose up -d
python -m app.database.init_db
Get-Content app\database\seed.sql -Raw | docker exec -i campus_postgres psql -U campus_admin -d campus_fanfest
```

Wait for the containers to become healthy before initializing the database.
## Milestone 4 — Cancellation and Seat Recovery

Campus Fan Fest supports cancellation of confirmed reservations through the web client.

### Cancellation Features

- Attendees can submit cancellation requests using a reservation ID.
- The API provides `POST /reservations/{reservation_id}/cancel`.
- Confirmed reservations are changed to `cancelled`.
- Available capacity is recalculated from confirmed reservations, so cancelling a reservation releases its seat.
- Repeated cancellation attempts do not release additional seats.
- Unknown reservations return HTTP 404.
- Reservations that are not confirmed return HTTP 409.
- Cancellation attempts and their outcomes are recorded in `cancellation_requests`.

### Reliability Testing

Tests T10–T14 exercised successful cancellation, repeated cancellation, unknown reservations, rejected reservations, and database outage recovery.

Detailed results and database evidence are available in `docs/cancellation_test_report.md`.

## Milestone 5 — Venue Changes and Background Notifications (Add-on 2)

The organizer can change an event's venue. Every attendee with a confirmed reservation is notified by a **separate notification process** that reads work from a Redis Stream and records **simulated** deliveries in PostgreSQL (no real email or text is sent).

### Upgrade an existing database

```powershell
Get-Content app\database\add_venue_changes.sql -Raw | docker exec -i campus_postgres psql -U campus_admin -d campus_fanfest
Get-Content app\database\seed.sql -Raw | docker exec -i campus_postgres psql -U campus_admin -d campus_fanfest
```

(A fresh database created with `python -m app.database.init_db` already includes these tables.)

### Run the three processes (three terminals, venv active)

```powershell
python -m uvicorn app.api.main:app --reload --port 8000
python -m app.processor.worker
python -m app.notifier.worker
```

### Change a venue

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/events/2/venue `
  -ContentType "application/json" -Body '{"new_venue": "South Campus - Room 204"}'
```

The response contains the `change_id`, `version`, previous and new venue, and recipient count.

### Inspect notification work

```powershell
python -m app.notifier.status                    # all changes
python -m app.notifier.status --change <change_id>   # per-recipient detail
```

or `GET /venue-changes/{change_id}` and `GET /attendees/{id}/notifications`. The web page shows each event's current venue and an attendee's notifications (older changes are labeled OLDER).

### Run the experiments (N01–N06)

Stop your own notification worker first (the script starts and stops its own), keep the API, PostgreSQL and Redis (Docker) running, then:

```powershell
python test_venue_notifications.py --yes
```

Results are written to `docs/venue_change_experiment_results.md` and `docs/evidence/venue_change/`. N06 stops and restarts the `campus_redis` container. The script **resets** the Miami Heat event's reservations (and anything referencing them) and the venue-change tables, so run it on a demonstration database; it refuses to run without `--yes`.

Documentation: `docs/venue_change_notifications.md` (architecture, data model, message contract, design explanation, limitations).
