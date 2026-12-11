# Venue Changes and Background Notifications (Milestone 3 Add-on 2)

**Scenario:** The organizer moves the Miami Heat Fan Watch Party to a different room. Every attendee with a confirmed reservation must be told, even if the notification process is down, restarts, or sees the same task twice.

Experiment evidence: `docs/venue_change_experiment_results.md` and `docs/evidence/venue_change/`. Reproduce with `test_venue_notifications.py` (see README).

## 1. Architecture

```text
 Organizer                                             (separate process)
    |  POST /events/{id}/venue                       +----------------------+
    v                                                |  Notification worker |
+---------+  1. one transaction   +------------+     |  python -m           |
|   API   |---------------------->| PostgreSQL |<----|  app.notifier.worker |
| FastAPI |  venue_changes,       |  (source   | 4. record simulated        |
|         |  events.venue,        |  of truth) |    delivery + status       |
|         |  recipients (frozen)  +------------+    (one transaction)       |
|         |                              ^                 ^   |            |
|         |  2. XADD one task per        | 5. XACK         |   | 3. read    |
|         |     recipient                |    after commit |   v            |
|         |----------------------->  +-------+  consumer group             |
+---------+  (202 returned here)     | Redis |  venue_notifiers             |
                                     | Stream|---------------------------->-+
                                     +-------+  venue_notifications
```

| Component | Role |
|---|---|
| API (`app/api/main.py`) | Accepts the change, commits it, publishes work, returns `202`. Never waits for deliveries. |
| PostgreSQL | Durable record of the change, the frozen recipient set, task state and the simulated delivery log. |
| Redis Stream `venue_notifications` | Carries one task per (change, attendee). Only a pointer to work already stored in PostgreSQL. |
| Notification worker (`app/notifier/worker.py`) | Separate process. Consumes tasks, writes simulated deliveries, acknowledges, and recovers unpublished work at startup. |
| Status command (`app/notifier/status.py`) | Shows pending / delivered / failed work and the Redis stream state. |

The worker is a separate OS process with its own entry point. It shares only PostgreSQL and Redis with the API and the reservation processor, and it can be stopped and started without touching either.

## 2. Data model

| Table | Purpose | Key constraints |
|---|---|---|
| `events` (+ `venue`, `venue_version`) | Current venue shown to clients. `venue_version` is the version of the latest accepted change (0 = original). | capacity unchanged |
| `venue_changes` | One row per accepted change: `change_id`, `event_id`, `version`, `previous_venue`, `new_venue`, `recipient_count`, `created_at`. | PK `change_id`; `UNIQUE (event_id, version)` |
| `venue_change_recipients` | The recipient set **frozen when the change was accepted**, plus per-recipient task state: `status` (`pending`/`delivered`/`failed`), `enqueued_at` (NULL = never published to Redis), `attempts`, `duplicate_tasks_suppressed`, `last_error`. | PK `(change_id, attendee_id)` |
| `notification_deliveries` | Simulated delivery log. One row per **successful** delivery with the message text and `venue_version`. | `UNIQUE (change_id, attendee_id)` |

Migration for an existing database: `app/database/add_venue_changes.sql` (idempotent; the same statements are appended to `schema.sql` for fresh installs).

## 3. Message contract (Redis Stream `venue_notifications`)

One stream entry per recipient, single field `payload` containing JSON:

```json
{
  "change_id": "2f880ced-d149-46a3-af26-9fd369ae08dc",
  "event_id": 2,
  "version": 1,
  "previous_venue": "South Campus - Original Room",
  "new_venue": "South Campus - Room 204",
  "attendee_id": 7
}
```

| Field | Meaning |
|---|---|
| `change_id` | Identifies the venue change; part of the idempotency key |
| `attendee_id` | Recipient; with `change_id` forms the idempotency key `(change_id, attendee_id)` |
| `version` | Per-event change number. Lets a consumer or client tell an older change from the latest |
| `event_id`, `previous_venue`, `new_venue` | Context for the message text |

Consumer group `venue_notifiers`, consumer `notifier_1`. Delivery semantics are **at least once**; correctness comes from the idempotent database write.

API contract:

| Endpoint | Behavior |
|---|---|
| `POST /events/{event_id}/venue` body `{"new_venue": "..."}` | `202` with `change_id`, `version`, `previous_venue`, `new_venue`, `recipient_count`, `queued_for_delivery`, `notification_work`. `404` unknown event, `409` venue unchanged, `422` invalid body. |
| `GET /venue-changes/{change_id}` | Counts of pending / delivered / failed, tasks not yet in Redis, delivery rows, duplicates suppressed, `is_latest`. |
| `GET /attendees/{id}/notifications` | Delivered notifications with `venue_version` and `is_latest`. |
| `GET /events` | Now includes `venue` and `venue_version`. |

## 4. Design explanation

**How are the event change, recipients, Redis work and delivery records connected?**
All four share the `change_id`. When the API accepts a change it opens one PostgreSQL transaction that (a) locks the event row, (b) inserts the `venue_changes` row with the next version, (c) updates `events.venue`, and (d) copies every `confirmed` reservation into `venue_change_recipients`. After the commit it publishes one Redis task per recipient, each carrying `change_id` and `attendee_id`, then sets `enqueued_at`. The worker uses the same two values to write `notification_deliveries`. Any delivery row can therefore be traced to its change, its intended recipient and its Redis task.

**What prevents duplicate successful delivery records?**
`UNIQUE (change_id, attendee_id)` on `notification_deliveries`. The worker inserts with `ON CONFLICT DO NOTHING`; if no row is inserted the task is a duplicate, the recipient's `duplicate_tasks_suppressed` counter is incremented, and the task is acknowledged. The database enforces this, so it holds regardless of how many times Redis delivers a task, or how many workers run. Because the key contains `change_id`, a second venue change has a different key and is never suppressed (N04).

**What if the venue update is saved but publishing to Redis fails?**
Implemented path: the change and recipients are already committed, so the API still returns `202`, with `notification_work: recorded_but_not_queued`. The affected recipient rows keep `enqueued_at IS NULL`. The worker runs a recovery sweep at startup (and every 10 seconds, ignoring changes younger than 5 seconds so it does not race the API) that republishes every `pending` recipient with `enqueued_at IS NULL`. Experiment N06 stops Redis, accepts a change, restarts Redis and the worker, and shows all 10 deliveries. Remaining limitation: the API's `XADD` and the `enqueued_at` update are not atomic, so a crash between them republishes a task that was already published; this creates a duplicate task, which the unique constraint handles. Recovery needs a worker running; with no worker, tasks wait in PostgreSQL (visible through the status command) until one starts.

**When is a task acknowledged, and what if processing stops first?**
The worker `XACK`s only after the PostgreSQL transaction that records the delivery (or a duplicate, or a permanent failure) has committed. If the process stops before the `XACK`, Redis keeps the task in the group's pending list. On restart the worker first reads its own pending entries (`XREADGROUP ... 0`), then claims entries idle for 30 seconds from other consumers (`XAUTOCLAIM`), then reads new entries. Experiment N05 crashes the worker after the first delivery commit and before its `XACK`: the task is seen again, detected as a duplicate, and the remaining 9 are delivered.

**How is an older change distinguished from the latest?**
Every change has a per-event `version`. Delivery rows and Redis tasks carry it, and the message text says `venue change v1`/`v2`. `events.venue_version` holds the latest version, so `is_latest = (delivery.venue_version == events.venue_version)` is computed by `GET /venue-changes/{id}`, `GET /attendees/{id}/notifications`, the status command, and the "My Venue Notifications" panel in the web page (OLDER vs LATEST). The event cards show the current venue from `events.venue`.

**Why does a simulated delivery record not prove exactly-once delivery to a real provider?**
The record only says our worker wrote a row. A real email/SMS call is a separate system that cannot join our PostgreSQL transaction. If the worker crashed after the provider accepted the message but before our row committed, the retry would send it again. If we write the row first and the send fails, we would believe it was sent. The provider may also accept a message that never reaches the person, and nothing here shows a human read it. Real exactly-once effects would need provider-side idempotency keys (and still depend on the provider honoring them). This project guarantees at most one *recorded* successful delivery.

**What the implementation guarantees, and its gaps**

Guarantees:
- A venue change and its recipient set are committed together, or not at all.
- An accepted change is never lost because Redis or the worker is down; unpublished or undelivered work stays identifiable in PostgreSQL.
- No attendee ever has more than one successful delivery record for one change.
- A retry, duplicate task, or worker crash between delivery and acknowledgment does not lose or multiply delivery records.
- A second change produces its own notifications.

Gaps and limitations:
- PostgreSQL and Redis do not update atomically. Publishing happens after the commit; the recovery sweep closes this gap rather than eliminating it.
- Delivery to Redis is at-least-once, so duplicate tasks occur by design and are made harmless in the database.
- Recovery depends on a worker being started; there is no supervisor or alerting beyond the status command.
- Recipients are chosen at acceptance time. Reservations confirmed or cancelled during recipient selection are out of scope (as the assignment states); an attendee who cancels after acceptance still receives the notification for the earlier change.
- The simulation does not model delivery to real contact points, provider failures other than a test hook, or user read receipts.
- A task that fails 3 times is marked `failed` and acknowledged; there is no automatic re-drive of failed tasks.
- Redis itself is a single instance (see Milestone 3 replication report); losing Redis data loses only the pointer, not the work, because of the recovery sweep.
