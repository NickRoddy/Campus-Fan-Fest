# Campus Fan Fest — Milestone 1 Documentation

## 1. System Architecture

### 1.1 System Overview

Campus Fan Fest is a distributed event reservation system that allows attendees to view campus events, request reservations, and check their reservation status.

The system uses multiple components that communicate with one another:

- **Web Client:** Provides the interface attendees use to interact with the system.
- **FastAPI:** Receives and validates client requests and communicates with the database and Redis.
- **Redis:** Acts as the message queue for reservation requests.
- **Reservation Processor:** Independently processes queued reservation requests.
- **PostgreSQL:** Stores authoritative information about attendees, events, reservations, and reservation requests.

The system separates receiving reservation requests from processing them. This allows the API to accept requests while the processor handles reservation decisions independently.

### 1.2 Components and Responsibilities

| Component | Responsibility |
|---|---|
| Web Client | Displays events, allows attendees to request reservations, and displays reservation status. |
| FastAPI | Provides API endpoints, validates input, retrieves event information, queues reservation requests, and returns reservation status. |
| Redis | Stores reservation messages in a stream until they are processed by the reservation worker. |
| Reservation Processor | Reads messages from Redis and applies reservation rules using PostgreSQL. |
| PostgreSQL | Stores attendee, event, reservation, and request information. It is the authoritative persistent database. |

### 1.3 Communication and Interfaces

The components communicate through the following interfaces:

| Communication | Protocol | Address / Service | Port |
|---|---|---|---|
| Web Client → FastAPI | HTTP | `127.0.0.1` | `8000` |
| FastAPI → PostgreSQL | PostgreSQL database protocol | `localhost` | `5434` |
| FastAPI → Redis | Redis protocol | `localhost` | `6380` |
| Reservation Processor → Redis | Redis protocol | `localhost` | `6380` |
| Reservation Processor → PostgreSQL | PostgreSQL database protocol | `localhost` | `5434` |

The web client communicates with FastAPI through HTTP endpoints. FastAPI and the reservation processor communicate with Redis and PostgreSQL using their respective client libraries.

### 1.4 Direction of Communication

The reservation process follows this sequence:

1. The attendee opens the web client.
2. The web client sends an HTTP request to FastAPI to retrieve available events.
3. The attendee submits a reservation request containing an attendee ID, event ID, and idempotency key.
4. FastAPI validates the request.
5. The API creates a reservation request record in PostgreSQL and publishes a message to the Redis stream named `reservations`.
6. The separate reservation processor reads the message from the Redis stream through a consumer group.
7. The processor checks the attendee, event, existing reservations, and remaining capacity in PostgreSQL.
8. PostgreSQL stores the reservation result and updates the reservation request status.
9. The attendee can use the web client to retrieve the latest status through the API.

### 1.5 Architecture Diagram

```mermaid
flowchart TD
    A["Attendee / Web Browser"] -->|"HTTP :8000"| B["FastAPI Application"]
    B -->|"Database queries"| D[("PostgreSQL :5434")]
    B -->|"Publish reservation message"| C[("Redis Stream: reservations :6380")]
    C -->|"Consumer group reads message"| E["Reservation Processor"]
    E -->|"Transaction and reservation updates"| D
    A -->|"Check reservation status"| B
    B -->|"Return reservation status"| A
```

### 1.6 Trust Boundaries and Data Access

The web browser is outside the application's trusted backend environment. Requests coming from the browser must be validated by FastAPI before they are accepted.

FastAPI acts as the entry point into the backend. It validates request fields and controls access to the database and message queue.

Redis and PostgreSQL are backend services and are not directly accessed by the web client.

Data-store access is separated as follows:

- **Web Client:** Accesses FastAPI through HTTP. It does not connect directly to Redis or PostgreSQL.
- **FastAPI:** Needs access to PostgreSQL for event information and reservation request records. It also needs access to Redis to publish reservation messages.
- **Reservation Processor:** Needs access to Redis to consume messages and PostgreSQL to validate and process reservations.
- **PostgreSQL:** Holds the authoritative records for the application.
- **Redis:** Holds messages used to coordinate reservation processing.

This separation limits direct database access and keeps reservation processing independent of the web interface.

---

## 2. Data Model

### 2.1 Database Overview

PostgreSQL is the authoritative persistent data store for Campus Fan Fest. It contains four main tables:

1. `attendees`
2. `events`
3. `reservations`
4. `reservation_requests`

### 2.2 Entities and Relationships

#### Attendees

Stores information about people who can make reservations.

| Field | Purpose |
|---|---|
| `attendee_id` | Primary key identifying an attendee. |
| `full_name` | Attendee's name. |
| `email` | Attendee's email address. |
| `created_at` | Date and time the attendee record was created. |

The email field must be unique so that the same email address cannot be registered multiple times.

#### Events

Stores information about campus events.

| Field | Purpose |
|---|---|
| `event_id` | Primary key identifying an event. |
| `event_name` | Name of the event. |
| `campus` | Campus where the event takes place. |
| `capacity` | Maximum number of confirmed reservations. |
| `created_at` | Date and time the event was created. |

The capacity must be greater than zero.

#### Reservations

Stores the actual reservation records.

| Field | Purpose |
|---|---|
| `reservation_id` | Primary key identifying a reservation. |
| `attendee_id` | Foreign key referencing an attendee. |
| `event_id` | Foreign key referencing an event. |
| `idempotency_key` | Unique identifier for a logical reservation request. |
| `status` | Current reservation result. |
| `created_at` | Date and time the reservation was created. |

The database enforces unique idempotency keys and prevents the same attendee from having more than one reservation for the same event.

#### Reservation Requests

Tracks requests submitted through the API, including requests that have not yet been processed.

| Field | Purpose |
|---|---|
| `request_id` | UUID primary key identifying the request. |
| `idempotency_key` | Unique identifier for the logical request. |
| `attendee_id` | Attendee associated with the request. |
| `event_id` | Event associated with the request. |
| `status` | Processing status of the request. |
| `reservation_id` | Foreign key referencing the resulting reservation, when one exists. |
| `created_at` | Date and time the request was created. |
| `updated_at` | Date and time the request was last updated. |

The attendee and event IDs are stored in the request record but are not enforced as foreign keys. The reservation processor validates these IDs against the attendee and event tables before creating a reservation.

### 2.3 Relationships

- One attendee can have reservations for multiple events.
- One event can have reservations from multiple attendees.
- Each reservation belongs to one attendee and one event.
- A reservation request is associated with an attendee and an event.
- A reservation request can reference the reservation created when it is successfully processed.

The relationship between attendees and events is many-to-many, represented through the reservations table.

### 2.4 Keys and Constraints

The database uses primary keys, foreign keys, and unique constraints to protect data integrity.

Important constraints include:

- `attendees.attendee_id` is the primary key.
- `attendees.email` must be unique.
- `events.event_id` is the primary key.
- `events.capacity` must be greater than zero.
- `reservations.reservation_id` is the primary key.
- `reservations.attendee_id` references `attendees.attendee_id`.
- `reservations.event_id` references `events.event_id`.
- `reservations.idempotency_key` must be unique.
- The combination of `reservations.attendee_id` and `reservations.event_id` must be unique.
- `reservation_requests.request_id` is the primary key.
- `reservation_requests.idempotency_key` must be unique.
- Reservation status values are restricted to the supported statuses.

The reservation_requests table does not enforce foreign-key constraints on its attendee and event IDs. These references are validated by the application during processing.

### 2.5 How the Data Model Enforces Reservation Rules

The system uses both application logic and database constraints to protect reservation data.

**Capacity enforcement:** The processor locks the event record using PostgreSQL's `SELECT ... FOR UPDATE` before checking confirmed reservations. This helps prevent concurrent requests from exceeding the event's capacity.

**One reservation per attendee per event:** The application checks whether the attendee already has a reservation for the event. The database also enforces a unique constraint on the attendee and event combination.

**Duplicate request prevention:** Unique idempotency keys prevent the same logical request from creating multiple reservations.

**Data integrity:** Foreign keys prevent reservations from referencing attendees or events that do not exist.

PostgreSQL is responsible for the authoritative reservation records and capacity-related data. Redis is used for messaging, not as the authoritative reservation database.

---

## 3. Message Contract

### 3.1 Purpose

The message contract defines the information the API sends to the reservation processor through Redis.

The Redis stream is named:

`reservations`

Each stream entry contains a `payload` field holding a JSON message.

### 3.2 Message Fields

A reservation message contains the following fields:

| Field | Type | Description |
|---|---|---|
| `request_id` | UUID string | Unique identifier for the submitted request. |
| `attendee_id` | Integer | Identifies the attendee requesting a reservation. |
| `event_id` | Integer | Identifies the event being requested. |
| `idempotency_key` | UUID string | Identifies the logical request and prevents duplicate processing. |

Example message:

```json
{
  "request_id": "51954fdb-af0f-448a-b8b3-40bf0f6c8ce2",
  "attendee_id": 2,
  "event_id": 3,
  "idempotency_key": "a-valid-uuid-value"
}
```

The UUID values in this example are illustrative.

### 3.3 Validation Rules

Before a request is placed into the queue, FastAPI validates its input.

- `attendee_id` must be an integer greater than zero.
- `event_id` must be an integer greater than zero.
- `idempotency_key` must be a valid UUID.
- The attendee must exist in PostgreSQL.
- The event must exist in PostgreSQL.
- The attendee must not already have a reservation for that event.
- The event must have available capacity.

The processor performs the database checks again when processing the message. This is important because availability can change after the API initially accepts a request.

### 3.4 Status Meanings

The system uses the following reservation request statuses:

| Status | Meaning |
|---|---|
| `pending` | The request has been accepted for processing but does not have a final reservation result yet. |
| `confirmed` | The reservation was successfully created. |
| `rejected` | The request could not be accepted, such as when the attendee does not exist or already has a reservation for that event. |
| `unavailable` | The requested event does not exist or does not have available capacity. |

### 3.5 Request Tracking and Logging

The system uses identifiers to connect the different stages of reservation processing.

- `request_id` identifies the individual reservation request.
- `idempotency_key` identifies the logical request and prevents duplicate reservations.
- `attendee_id` identifies the person making the request.
- `event_id` identifies the requested event.
- The Redis stream message ID identifies the message stored in Redis.

These identifiers help trace a request from the API to Redis, the processor, and PostgreSQL.

---

## 4. First Complete Reservation Path

The first complete reservation path connects the web client, API, Redis, reservation processor, and PostgreSQL.

### 4.1 Request Submission

The attendee selects an event and submits a reservation request through the web client.

The client sends the request to:

`POST /reservations`

The API validates the submitted information and creates a request record in PostgreSQL.

### 4.2 Message Queue

After creating the request record, the API publishes the reservation message to the Redis stream named `reservations`.

The message contains the request ID, attendee ID, event ID, and idempotency key.

The API initially returns a pending status because the reservation processor has not necessarily completed the request.

### 4.3 Reservation Processing

The separate worker reads messages from Redis using a consumer group.

The processor checks the attendee and event in PostgreSQL, checks for existing reservations, and checks event capacity.

If the reservation is valid and capacity remains, the processor creates a confirmed reservation and updates the corresponding request status.

If the request cannot be accepted, the processor records the appropriate rejected or unavailable result.

### 4.4 Retrieving the Result

The attendee can check the request status using:

`GET /reservations/{idempotency_key}`

The API retrieves the request information from PostgreSQL and returns the current status to the client.

This allows the attendee to see whether the reservation is still pending, confirmed, rejected, or unavailable.

### 4.5 First-Path Verification

The first complete path was tested by submitting reservation requests through the API and checking their results through the status endpoint.

The system was also checked directly in PostgreSQL to verify that reservation records and request statuses matched the results returned to the client.

Evidence for this requirement should include:

- A screenshot of the client submitting a reservation.
- The API response containing the request information.
- The Redis stream or processor output showing message processing.
- A PostgreSQL query showing the resulting reservation and request status.
- A screenshot of the client retrieving the final status.

---

## 5. Fictional Data

### 5.1 Required Events

The system's initial dataset must include the following required events:

| Event | Campus | Capacity |
|---|---|---:|
| San Francisco 49ers Fan Watch Party | North Campus | 49 |
| Miami Heat Fan Watch Party | South Campus | 30 |
| WWE History Night: Ric Flair Career Discussion | North Campus | 16 |

### 5.2 Attendee Data

The database uses fictional attendee records for development and testing.

At least 20 fictional attendees should be available to test reservation requests, concurrent submissions, duplicate requests, and capacity limits.

All attendee information used in testing should be fictional rather than real personal information.

### 5.3 Test Data Purpose

The event and attendee data supports testing of:

- Successful reservations.
- Duplicate reservation requests.
- Multiple requests from the same attendee for one event.
- Events reaching full capacity.
- Invalid attendee and event identifiers.
- Concurrent reservation requests.

---

## 6. Design Decisions

### Decision 1: Use Redis as a Message Queue

**Selected design:** Redis Streams is used to queue reservation requests between FastAPI and the separate reservation processor.

**Alternative considered:** The API could process every reservation immediately without a message queue.

**Reason for selection:** Separating request submission from reservation processing allows the API to respond with a pending status while the worker processes requests independently. It also demonstrates communication between separate distributed components.

**Trade-off:** The system has additional infrastructure to configure and monitor. The API and worker must both be able to communicate with Redis.

### Decision 2: Use PostgreSQL as the Authoritative Reservation Database

**Selected design:** PostgreSQL stores attendees, events, reservations, and reservation request statuses.

**Alternative considered:** Redis could be used as the primary location for reservation and capacity information.

**Reason for selection:** PostgreSQL provides relational tables, primary keys, foreign keys, unique constraints, and transactions. These features help maintain consistency when multiple attendees request reservations at the same time.

**Trade-off:** The system must coordinate Redis messages with PostgreSQL transactions. A message publication failure after a request record is inserted can leave a request pending, so this is an area for further reliability improvements.

---

## 7. Milestone 1 Completion Checklist

- [ ] Architecture and component responsibilities documented.
- [ ] Communication protocols, addresses, and ports documented.
- [ ] Trust boundaries and data-store access documented.
- [ ] Data entities, relationships, keys, and constraints documented.
- [ ] Reservation rules and database enforcement explained.
- [ ] Redis message contract documented.
- [ ] Status meanings and request identifiers documented.
- [ ] First complete client-to-database reservation path demonstrated.
- [ ] Three required events loaded into PostgreSQL.
- [ ] At least 20 fictional attendees loaded into PostgreSQL.
- [ ] At least two design decisions and alternatives documented.
- [ ] README setup, startup, testing, and shutdown instructions completed.
- [ ] Architecture and data model diagrams included.
- [ ] Source code, documentation, and test evidence committed to the private repository.
- [ ] Milestone 1 ZIP package prepared.
- [ ] 3–5 minute Milestone 1 recording completed.


---

## 8. Milestone 3 — Distributed Reliability and Recovery

### 8.1 PostgreSQL and Redis Persistence

PostgreSQL is the authoritative database for attendee, event, reservation, and reservation request records. It uses a Docker named volume named `postgres_data` to preserve database files across container restarts.

Redis handles reservation messaging through the `reservations` stream. Redis persistence is enabled through append-only file (AOF) mode and the `redis_data` Docker volume.

The application uses separate persistent storage for each service. Redis messages and PostgreSQL records serve different purposes and should not be treated as interchangeable.

### 8.2 Redis Replication Experiment

A temporary Redis 7 replica was configured on the Docker network alongside the primary Redis container.

The experiment demonstrated:

- Successful replication of a value written to the primary.
- Stale replica data while the replica was disconnected.
- Replication recovery after reconnecting the replica.
- Retention of previously replicated data when the primary stopped.
- No automatic promotion of the replica because failover was not configured.
- Successful reconnection and verification of both test values after restarting the primary.

The replica was temporary and was removed after testing. It was not part of the application's normal runtime configuration.

The experiment used two containers on the same Docker host, so it did not demonstrate protection against host or physical disk failure.

See `docs/milestone3_replication_report.md` for the full procedure and results.

### 8.3 Reservation Processing and Message Acknowledgment

The reservation processor uses the Redis consumer group `reservation_processors` and consumer name `processor_1`.

The processor reads pending messages assigned to its consumer before reading new messages. After processing a message, it updates the reservation request in PostgreSQL and acknowledges the Redis message using `XACK`.

PostgreSQL remains authoritative for reservation results. Redis acknowledgment indicates that the processor has completed its message-handling path; it does not independently confirm that a reservation exists.

### 8.4 Incident Recovery Experiment

A controlled interruption was tested after a reservation had been committed to PostgreSQL but before the reservation request status was updated and the Redis message was acknowledged.

The test demonstrated the following:

1. A reservation request was submitted through the API.
2. The Redis message was delivered to `processor_1`.
3. The processor's reservation creation operation committed reservation ID `15022` in PostgreSQL.
4. The request status update and Redis acknowledgment were intentionally skipped.
5. The request remained pending, while the reservation itself was confirmed.
6. Redis reported one pending message.
7. The worker was restarted using the same consumer identity.
8. The pending message was processed again.
9. The request was updated to confirmed and linked to reservation ID `15022`.
10. The final database verification showed exactly one reservation, and Redis reported zero pending messages.

This experiment demonstrated recovery from an interruption between the reservation database commit and message acknowledgment. It also demonstrated why idempotent reservation processing is important: replaying the message did not create a second reservation.

See `docs/milestone3_incident_recovery_report.md` for the recorded test identifiers and evidence.

### 8.5 Recovery Limitations

The incident experiment verified recovery using the same consumer identity, `processor_1`.

The current worker checks pending messages assigned to its own consumer. It does not implement `XAUTOCLAIM` or `XCLAIM` to take ownership of pending messages assigned to a different failed consumer.

Therefore, recovery of messages abandoned by a different consumer has not been demonstrated and requires additional implementation and testing.

The Redis replication experiment also did not configure automatic failover. These limitations should be considered when extending the application beyond its current demonstration environment.

### 8.6 Reliability Design Conclusions

The experiments demonstrate several important distributed-system principles:

- PostgreSQL transactions and constraints protect authoritative reservation data.
- Redis Streams provide asynchronous communication between the API and reservation processor.
- Idempotency helps prevent duplicate reservations when messages are replayed.
- Pending-message tracking makes interrupted processing observable.
- Redis replication provides an additional data copy but may temporarily be stale.
- Replication alone does not provide automatic failover or independent backup protection.
- Recovery behavior must be tested at the boundaries between database commits, message processing, and acknowledgments.

### 8.7 Milestone 3 Evidence

The following reports document the reliability and recovery work:

- `docs/milestone3_replication_report.md`
- `docs/milestone3_incident_recovery_report.md`


## 9. Reservation Cancellation and Seat Recovery

### 9.1 Cancellation API

The FastAPI application provides the endpoint:

`POST /reservations/{reservation_id}/cancel`

The endpoint accepts a reservation ID and invokes the database cancellation operation.

### 9.2 Transaction and Concurrency Control

The cancellation operation:

1. Identifies the event associated with the reservation.
2. Locks the event row using PostgreSQL `SELECT ... FOR UPDATE`.
3. Locks the reservation row.
4. Checks the current reservation status.
5. Changes a confirmed reservation to `cancelled`.
6. Records the cancellation outcome in `cancellation_requests`.

The event lock coordinates cancellation with reservation creation, which also locks the event before checking capacity. This helps prevent concurrent reservation and cancellation operations from producing inconsistent capacity results.

### 9.3 Seat Recovery

The application calculates available capacity using the event capacity minus the number of confirmed reservations.

A cancelled reservation is no longer counted as confirmed. Therefore, its seat becomes available without maintaining a separate seat counter.

### 9.4 Cancellation History

The `cancellation_requests` table records cancellation attempts, including the requested reservation ID, associated reservation when available, outcome status, and timestamp.

Supported outcomes demonstrated during testing include:

- `cancelled`
- `already_cancelled`
- `not_found`
- `not_confirmed`

An attempt made while PostgreSQL was unavailable could not be recorded because the database was inaccessible.

### 9.5 Failure Recovery

A controlled database outage was tested during cancellation of reservation 15021. After PostgreSQL was restarted, the reservation remained `confirmed`. This verified that the failed operation did not partially change the reservation.

### 9.6 Cancellation Test Evidence

The cancellation test report is located at:

`docs/cancellation_test_report.md`

Tests T10–T14 cover successful cancellation, duplicate cancellation, unknown reservations, non-confirmed reservations, and database outage recovery.

## 9. Add-on 2 — Venue Changes and Background Notifications

A third process, the **notification worker** (`python -m app.notifier.worker`), was added. It runs independently of the API and the reservation processor.

Workflow: the organizer calls `POST /events/{id}/venue`; the API commits the venue change, a version number and the frozen list of confirmed recipients in one PostgreSQL transaction, publishes one task per recipient to the Redis Stream `venue_notifications`, and returns `202`. The notification worker reads the tasks through consumer group `venue_notifiers`, writes a simulated delivery to `notification_deliveries` (unique per change and attendee), and acknowledges the task only after the commit. Unpublished work is republished by a recovery sweep.

New tables: `venue_changes`, `venue_change_recipients`, `notification_deliveries`; new `events` columns `venue` and `venue_version`.

Full architecture diagram, data model, message contract, design explanation and limitations: `docs/venue_change_notifications.md`. Experiments N01–N06: `docs/venue_change_experiment_results.md`.
