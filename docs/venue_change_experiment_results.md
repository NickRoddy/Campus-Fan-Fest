# Venue-change notification experiment results (N01-N06)

Run at 2026-12-10 23:36:49 against event **Miami Heat Fan Watch Party**. All attendees are fictional (ids 1-20). Starting reservations are inserted directly into PostgreSQL (attendees 1-10 `confirmed`; 11 `cancelled`, 12 `rejected`, 13 `pending`, 14 `unavailable`) so each experiment starts from a known state. Venue changes go through the real HTTP API and notifications through the real worker and Redis.

## N01. Change the venue while the notification process is running

**Prediction:** The API returns quickly with 202; event venue becomes 'South Campus - Room 204' (v1); 10 recipients (attendees 1-10) each get exactly one successful delivery; attendees 11-14 (cancelled/rejected/pending/unavailable) get none.

**Procedure:**
1. Reset event to the original venue with attendees 1-10 confirmed and 11-14 in other states.
2. Start the notification worker.
3. `POST /events/{id}/venue` with `{"new_venue": "South Campus - Room 204"}`.
4. Wait until all tasks are delivered; query recipients, deliveries and the status command.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Request/change identifier:** change_id `966707b8-e127-41fc-a723-993aa37446e5`, version 1, API status 202, API response time 2385 ms, recipient_count 10, queued 10

**Ending state:** event 2 venue = `South Campus - Room 204` (version 1), capacity 30, confirmed reservations = 10, venue changes recorded = 1, successful delivery records = 10


| attendee | task status | in Redis | attempts | duplicate tasks suppressed |
|---:|---|---|---:|---:|
| 1 | delivered | True | 1 | 0 |
| 2 | delivered | True | 1 | 0 |
| 3 | delivered | True | 1 | 0 |
| 4 | delivered | True | 1 | 0 |
| 5 | delivered | True | 1 | 0 |
| 6 | delivered | True | 1 | 0 |
| 7 | delivered | True | 1 | 0 |
| 8 | delivered | True | 1 | 0 |
| 9 | delivered | True | 1 | 0 |
| 10 | delivered | True | 1 | 0 |

| delivery_id | attendee | venue version | change (first 8) | delivered at |
|---:|---:|---:|---|---|
| 293 | 1 | 1 | 966707b8 | 04:36:54 |
| 294 | 2 | 1 | 966707b8 | 04:36:54 |
| 295 | 3 | 1 | 966707b8 | 04:36:55 |
| 296 | 4 | 1 | 966707b8 | 04:36:55 |
| 297 | 5 | 1 | 966707b8 | 04:36:55 |
| 298 | 6 | 1 | 966707b8 | 04:36:55 |
| 299 | 7 | 1 | 966707b8 | 04:36:55 |
| 300 | 8 | 1 | 966707b8 | 04:36:55 |
| 301 | 9 | 1 | 966707b8 | 04:36:55 |
| 302 | 10 | 1 | 966707b8 | 04:36:55 |

- PASS: current venue shown by GET /events = `South Campus - Room 204` (v1)
- PASS: 10 delivery records for 10 distinct recipients (expected 10 / 10)
- PASS: attendees 11-14 (not confirmed) have 0 delivery records and are not recipients
- PASS: API returned 202 in 2385 ms without waiting for delivery

## N02. Stop the notification process, accept a venue change, restart

**Prediction:** With the worker stopped the venue still changes (v1) and the change is recorded; 10 tasks are visible as pending (0 delivered); after restart all 10 get one delivery.

**Procedure:**
1. Reset state; make sure no worker is running.
2. `POST /events/{id}/venue` with `{"new_venue": "South Campus - Room 204"}`.
3. Run the status command to identify pending work.
4. Start the worker; wait; query recipients, deliveries and status again.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Change identifier:** `da9ce32f-3323-47cd-b5f1-1d4b4371ca08` (v1), API status 202, queued 10

**State while worker is stopped:** event 2 venue = `South Campus - Room 204` (version 1), capacity 30, confirmed reservations = 10, venue changes recorded = 1, successful delivery records = 0


Status command output while the worker was stopped (`docs/evidence/venue_change/N02_status_before_restart.txt`):
```
change da9ce32f-3323-47cd-b5f1-1d4b4371ca08  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
  South Campus - Original Room  ->  South Campus - Room 204
  recipients=10  pending=10  delivered=0  failed=0
  not yet published to Redis=0  successful delivery records=0  duplicate tasks suppressed=0
  attendee  status     in_redis  attempts  dup_suppressed  last_error
  1         pending    True      0         0               
  2         pending    True      0         0               
  3         pending    True      0         0               
  4         pending    True      0         0               
  5         pending    True      0         0               
  6         pending    True      0         0               
  7         pending    True      0         0               
  8         pending    True      0         0               
  9         pending    True      0         0               
  10        pending    True      0         0               
redis stream 'venue_notifications': length=10 (no consumer group yet)
```
- PASS: change recorded and visible; pending=10, delivered=0, deliveries=0

Status command output after the worker restarted:
```
change da9ce32f-3323-47cd-b5f1-1d4b4371ca08  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
  South Campus - Original Room  ->  South Campus - Room 204
  recipients=10  pending=0  delivered=10  failed=0
  not yet published to Redis=0  successful delivery records=10  duplicate tasks suppressed=0
  attendee  status     in_redis  attempts  dup_suppressed  last_error
  1         delivered  True      1         0               
  2         delivered  True      1         0               
  3         delivered  True      1         0               
  4         delivered  True      1         0               
  5         delivered  True      1         0               
  6         delivered  True      1         0               
  7         delivered  True      1         0               
  8         delivered  True      1         0               
  9         delivered  True      1         0               
  10        delivered  True      1         0               
redis stream 'venue_notifications': length=10 unacknowledged=0 lag=0
```
| attendee | task status | in Redis | attempts | duplicate tasks suppressed |
|---:|---|---|---:|---:|
| 1 | delivered | True | 1 | 0 |
| 2 | delivered | True | 1 | 0 |
| 3 | delivered | True | 1 | 0 |
| 4 | delivered | True | 1 | 0 |
| 5 | delivered | True | 1 | 0 |
| 6 | delivered | True | 1 | 0 |
| 7 | delivered | True | 1 | 0 |
| 8 | delivered | True | 1 | 0 |
| 9 | delivered | True | 1 | 0 |
| 10 | delivered | True | 1 | 0 |

| delivery_id | attendee | venue version | change (first 8) | delivered at |
|---:|---:|---:|---|---|
| 303 | 1 | 1 | da9ce32f | 04:37:08 |
| 304 | 2 | 1 | da9ce32f | 04:37:08 |
| 305 | 3 | 1 | da9ce32f | 04:37:08 |
| 306 | 4 | 1 | da9ce32f | 04:37:08 |
| 307 | 5 | 1 | da9ce32f | 04:37:08 |
| 308 | 6 | 1 | da9ce32f | 04:37:08 |
| 309 | 7 | 1 | da9ce32f | 04:37:08 |
| 310 | 8 | 1 | da9ce32f | 04:37:08 |
| 311 | 9 | 1 | da9ce32f | 04:37:08 |
| 312 | 10 | 1 | da9ce32f | 04:37:08 |

- PASS: after restart: 10 delivery records for 10 distinct recipients (expected 10 / 10)

## N03. Deliver the same notification task more than once

**Prediction:** 10 deliveries exist after the first pass. Re-injecting the same 10 tasks plus 2 extra copies for attendee 3 (12 duplicate tasks) leaves exactly 10 delivery records; 12 duplicates are counted as suppressed.

**Procedure:**
1. Reset; start worker; accept the change; wait for 10 deliveries.
2. Publish duplicate copies of the same stream tasks directly to Redis (same change_id, same attendees).
3. Wait for the worker to drain the stream; count delivery rows per attendee.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Change identifier:** `cd9ffd6c-450d-4faa-a089-b3d15e01ec38` (v1). First pass complete: 10 delivery records.
Injected 12 duplicate tasks (attendees 1-10 once, attendee 3 two extra times).

| attendee | task status | in Redis | attempts | duplicate tasks suppressed |
|---:|---|---|---:|---:|
| 1 | delivered | True | 1 | 1 |
| 2 | delivered | True | 1 | 1 |
| 3 | delivered | True | 1 | 3 |
| 4 | delivered | True | 1 | 1 |
| 5 | delivered | True | 1 | 1 |
| 6 | delivered | True | 1 | 1 |
| 7 | delivered | True | 1 | 1 |
| 8 | delivered | True | 1 | 1 |
| 9 | delivered | True | 1 | 1 |
| 10 | delivered | True | 1 | 1 |

| delivery_id | attendee | venue version | change (first 8) | delivered at |
|---:|---:|---:|---|---|
| 313 | 1 | 1 | cd9ffd6c | 04:37:16 |
| 314 | 2 | 1 | cd9ffd6c | 04:37:16 |
| 315 | 3 | 1 | cd9ffd6c | 04:37:16 |
| 316 | 4 | 1 | cd9ffd6c | 04:37:16 |
| 317 | 5 | 1 | cd9ffd6c | 04:37:16 |
| 318 | 6 | 1 | cd9ffd6c | 04:37:16 |
| 319 | 7 | 1 | cd9ffd6c | 04:37:16 |
| 320 | 8 | 1 | cd9ffd6c | 04:37:16 |
| 321 | 9 | 1 | cd9ffd6c | 04:37:17 |
| 322 | 10 | 1 | cd9ffd6c | 04:37:17 |

- PASS: 10 delivery records for 10 attendees after 12 duplicate tasks (expected 10 / 10)
- PASS: attendee 3 (received 3 copies of the task) has 1 delivery record
- PASS: 12 duplicate tasks were detected and suppressed (expected 12)

## N04. Change the venue a second time

**Prediction:** Second change gets a new change_id and version 2. Between the changes attendee 10 cancels and attendee 15 confirms, so v2 recipients are attendees 1-9 and 15. All 10 get a v2 delivery (total 20 rows: 10 for v1, 10 for v2); v1 is reported as OLDER and v2 as LATEST.

**Procedure:**
1. Reset; start worker; accept change 1 and wait for 10 deliveries.
2. Cancel attendee 10's reservation and confirm attendee 15 (changes made *between* venue changes).
3. `POST` a second venue change `South Campus - Room 310`; wait.
4. Query both changes, deliveries, the status command and `/attendees/{id}/notifications`.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Change 1:** `6b6ccd4d-c1db-460a-a673-448689ab38ae` v1 (South Campus - Original Room -> South Campus - Room 204)
**Change 2:** `09fe517c-9871-4312-8af4-50a710a1911e` v2 (South Campus - Room 204 -> South Campus - Room 310)

**Ending state:** event 2 venue = `South Campus - Room 310` (version 2), capacity 30, confirmed reservations = 10, venue changes recorded = 2, successful delivery records = 20


Recipients of change 2:

| attendee | task status | in Redis | attempts | duplicate tasks suppressed |
|---:|---|---|---:|---:|
| 1 | delivered | True | 1 | 0 |
| 2 | delivered | True | 1 | 0 |
| 3 | delivered | True | 1 | 0 |
| 4 | delivered | True | 1 | 0 |
| 5 | delivered | True | 1 | 0 |
| 6 | delivered | True | 1 | 0 |
| 7 | delivered | True | 1 | 0 |
| 8 | delivered | True | 1 | 0 |
| 9 | delivered | True | 1 | 0 |
| 15 | delivered | True | 1 | 0 |

All deliveries (both changes):

| delivery_id | attendee | venue version | change (first 8) | delivered at |
|---:|---:|---:|---|---|
| 335 | 1 | 1 | 6b6ccd4d | 04:37:25 |
| 336 | 2 | 1 | 6b6ccd4d | 04:37:25 |
| 337 | 3 | 1 | 6b6ccd4d | 04:37:25 |
| 338 | 4 | 1 | 6b6ccd4d | 04:37:26 |
| 339 | 5 | 1 | 6b6ccd4d | 04:37:26 |
| 340 | 6 | 1 | 6b6ccd4d | 04:37:26 |
| 341 | 7 | 1 | 6b6ccd4d | 04:37:26 |
| 342 | 8 | 1 | 6b6ccd4d | 04:37:26 |
| 343 | 9 | 1 | 6b6ccd4d | 04:37:26 |
| 344 | 10 | 1 | 6b6ccd4d | 04:37:26 |
| 345 | 1 | 2 | 09fe517c | 04:37:28 |
| 346 | 2 | 2 | 09fe517c | 04:37:28 |
| 347 | 3 | 2 | 09fe517c | 04:37:28 |
| 348 | 4 | 2 | 09fe517c | 04:37:28 |
| 349 | 5 | 2 | 09fe517c | 04:37:28 |
| 350 | 6 | 2 | 09fe517c | 04:37:28 |
| 351 | 7 | 2 | 09fe517c | 04:37:29 |
| 352 | 8 | 2 | 09fe517c | 04:37:29 |
| 353 | 9 | 2 | 09fe517c | 04:37:29 |
| 354 | 15 | 2 | 09fe517c | 04:37:29 |

`GET /attendees/3/notifications`:
```
[
  {
    "change_id": "6b6ccd4d-c1db-460a-a673-448689ab38ae",
    "event_id": 2,
    "venue_version": 1,
    "message": "[SIMULATED] 'Miami Heat Fan Watch Party' moved to South Campus - Room 204 (venue change v1, change 6b6ccd4d-c1db-460a-a673-448689ab38ae)",
    "delivered_at": "2026-12-11 04:37:25",
    "is_latest": false
  },
  {
    "change_id": "09fe517c-9871-4312-8af4-50a710a1911e",
    "event_id": 2,
    "venue_version": 2,
    "message": "[SIMULATED] 'Miami Heat Fan Watch Party' moved to South Campus - Room 310 (venue change v2, change 09fe517c-9871-4312-8af4-50a710a1911e)",
    "delivered_at": "2026-12-11 04:37:28",
    "is_latest": true
  }
]
```
- PASS: second change has a different change_id and version 2
- PASS: v2 recipient set = attendees 1-9 and 15 (got [1, 2, 3, 4, 5, 6, 7, 8, 9, 15])
- PASS: v1: (10, 10), v2: (10, 10) (rows, distinct) = (10,10) each
- PASS: attendee 10 (cancelled between changes) has the v1 delivery only; attendee 15 has the v2 delivery only
- PASS: v1 reported is_latest=False (OLDER), v2 is_latest=True (LATEST)
- PASS: attendee 3's notifications list v1 as not latest and v2 as latest

## N05. Interrupt the worker after recording a delivery but before acknowledging

**Prediction:** The worker exits right after committing the first delivery record and before XACK. Afterwards: 1 delivery, 9 tasks still pending, Redis shows unacknowledged tasks. After restart the first task is seen again and suppressed as a duplicate (not a second delivery); the other 9 are delivered. Final: 10 deliveries, 0 unacknowledged.

**Procedure:**
1. Reset; start the worker with `NOTIFIER_CRASH_AFTER_DELIVERY=1` (hook that calls `os._exit(1)` after the delivery commit, before `XACK`).
2. Accept a venue change; the worker crashes after its first delivery record.
3. Inspect PostgreSQL and Redis; restart the worker normally; wait; inspect again.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Change identifier:** `aa6f3b3f-0456-4828-8873-1fc02d00bdca` (v1). Worker exit code after the simulated crash: 1

Status after the crash (`docs/evidence/venue_change/N05_status_after_crash.txt`):
```
change aa6f3b3f-0456-4828-8873-1fc02d00bdca  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
  South Campus - Original Room  ->  South Campus - Room 204
  recipients=10  pending=9  delivered=1  failed=0
  not yet published to Redis=0  successful delivery records=1  duplicate tasks suppressed=0
  attendee  status     in_redis  attempts  dup_suppressed  last_error
  1         delivered  True      1         0               
  2         pending    True      0         0               
  3         pending    True      0         0               
  4         pending    True      0         0               
  5         pending    True      0         0               
  6         pending    True      0         0               
  7         pending    True      0         0               
  8         pending    True      0         0               
  9         pending    True      0         0               
  10        pending    True      0         0               
redis stream 'venue_notifications': length=10 unacknowledged=1 lag=9
```
- PASS: after crash: delivered=1, pending=9, unacknowledged Redis tasks=1
The attendee delivered before the crash was attendee 1.

Status after restart:
```
change aa6f3b3f-0456-4828-8873-1fc02d00bdca  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
  South Campus - Original Room  ->  South Campus - Room 204
  recipients=10  pending=0  delivered=10  failed=0
  not yet published to Redis=0  successful delivery records=10  duplicate tasks suppressed=1
  attendee  status     in_redis  attempts  dup_suppressed  last_error
  1         delivered  True      1         1               
  2         delivered  True      1         0               
  3         delivered  True      1         0               
  4         delivered  True      1         0               
  5         delivered  True      1         0               
  6         delivered  True      1         0               
  7         delivered  True      1         0               
  8         delivered  True      1         0               
  9         delivered  True      1         0               
  10        delivered  True      1         0               
redis stream 'venue_notifications': length=10 unacknowledged=0 lag=0
```
| attendee | task status | in Redis | attempts | duplicate tasks suppressed |
|---:|---|---|---:|---:|
| 1 | delivered | True | 1 | 1 |
| 2 | delivered | True | 1 | 0 |
| 3 | delivered | True | 1 | 0 |
| 4 | delivered | True | 1 | 0 |
| 5 | delivered | True | 1 | 0 |
| 6 | delivered | True | 1 | 0 |
| 7 | delivered | True | 1 | 0 |
| 8 | delivered | True | 1 | 0 |
| 9 | delivered | True | 1 | 0 |
| 10 | delivered | True | 1 | 0 |

| delivery_id | attendee | venue version | change (first 8) | delivered at |
|---:|---:|---:|---|---|
| 355 | 1 | 1 | aa6f3b3f | 04:37:45 |
| 357 | 2 | 1 | aa6f3b3f | 04:37:49 |
| 358 | 3 | 1 | aa6f3b3f | 04:37:49 |
| 359 | 4 | 1 | aa6f3b3f | 04:37:49 |
| 360 | 5 | 1 | aa6f3b3f | 04:37:50 |
| 361 | 6 | 1 | aa6f3b3f | 04:37:50 |
| 362 | 7 | 1 | aa6f3b3f | 04:37:50 |
| 363 | 8 | 1 | aa6f3b3f | 04:37:50 |
| 364 | 9 | 1 | aa6f3b3f | 04:37:50 |
| 365 | 10 | 1 | aa6f3b3f | 04:37:50 |

- PASS: final: 10 delivery records for 10 attendees (expected 10 / 10)
- PASS: attendee 1 (delivered before crash) was retried and suppressed 1 time(s), still 1 delivery row
- PASS: no unacknowledged tasks remain in Redis (0)

## N06 (supplemental). Venue saved but publishing to Redis fails

**Prediction:** With Redis stopped the API still returns 202 and records the change and 10 recipients, marked as not yet in Redis. After Redis and the worker restart, startup recovery republishes the 10 tasks and each recipient gets one delivery.

**Procedure:**
1. Reset; stop Redis; no worker running.
2. `POST` a venue change; inspect PostgreSQL and the status command.
3. Start Redis, then the worker (its startup recovery republishes unpublished work); wait; inspect.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Change identifier:** `864e3c69-8f25-4bbc-bca6-3cebb0c070a4`; API status 202; notification_work = `recorded_but_not_queued: Redis unavailable; the notification process will publish it during recovery`

Status while Redis was down:
```
change 864e3c69-8f25-4bbc-bca6-3cebb0c070a4  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
  South Campus - Original Room  ->  South Campus - Room 204
  recipients=10  pending=10  delivered=0  failed=0
  not yet published to Redis=10  successful delivery records=0  duplicate tasks suppressed=0
  attendee  status     in_redis  attempts  dup_suppressed  last_error
  1         pending    False     0         0               
  2         pending    False     0         0               
  3         pending    False     0         0               
  4         pending    False     0         0               
  5         pending    False     0         0               
  6         pending    False     0         0               
  7         pending    False     0         0               
  8         pending    False     0         0               
  9         pending    False     0         0               
  10        pending    False     0         0               
redis: unavailable or no stream (ConnectionError)
```
- PASS: change recorded with 10 recipients; 10 not yet in Redis

Status after recovery:
```
change 864e3c69-8f25-4bbc-bca6-3cebb0c070a4  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
  South Campus - Original Room  ->  South Campus - Room 204
  recipients=10  pending=0  delivered=10  failed=0
  not yet published to Redis=0  successful delivery records=10  duplicate tasks suppressed=0
  attendee  status     in_redis  attempts  dup_suppressed  last_error
  1         delivered  True      1         0               
  2         delivered  True      1         0               
  3         delivered  True      1         0               
  4         delivered  True      1         0               
  5         delivered  True      1         0               
  6         delivered  True      1         0               
  7         delivered  True      1         0               
  8         delivered  True      1         0               
  9         delivered  True      1         0               
  10        delivered  True      1         0               
redis stream 'venue_notifications': length=10 unacknowledged=0 lag=0
```
| delivery_id | attendee | venue version | change (first 8) | delivered at |
|---:|---:|---:|---|---|
| 366 | 1 | 1 | 864e3c69 | 04:38:56 |
| 367 | 2 | 1 | 864e3c69 | 04:38:56 |
| 368 | 3 | 1 | 864e3c69 | 04:38:56 |
| 369 | 4 | 1 | 864e3c69 | 04:38:56 |
| 370 | 5 | 1 | 864e3c69 | 04:38:56 |
| 371 | 6 | 1 | 864e3c69 | 04:38:56 |
| 372 | 7 | 1 | 864e3c69 | 04:38:56 |
| 373 | 8 | 1 | 864e3c69 | 04:38:56 |
| 374 | 9 | 1 | 864e3c69 | 04:38:56 |
| 375 | 10 | 1 | 864e3c69 | 04:38:56 |

- PASS: recovery delivered 10 records for 10 attendees (expected 10 / 10)

## Summary

21 of 21 checks passed.
