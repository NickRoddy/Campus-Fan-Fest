# Venue-change notification experiment results (N01-N06)

Run at 2026-12-10 23:29:51 against event **Miami Heat Fan Watch Party**. All attendees are fictional (ids 1-20). Starting reservations are inserted directly into PostgreSQL (attendees 1-10 `confirmed`; 11 `cancelled`, 12 `rejected`, 13 `pending`, 14 `unavailable`) so each experiment starts from a known state. Venue changes go through the real HTTP API and notifications through the real worker and Redis.

## N01. Change the venue while the notification process is running

**Prediction:** The API returns quickly with 202; event venue becomes 'South Campus - Room 204' (v1); 10 recipients (attendees 1-10) each get exactly one successful delivery; attendees 11-14 (cancelled/rejected/pending/unavailable) get none.

**Procedure:**
1. Reset event to the original venue with attendees 1-10 confirmed and 11-14 in other states.
2. Start the notification worker.
3. `POST /events/{id}/venue` with `{"new_venue": "South Campus - Room 204"}`.
4. Wait until all tasks are delivered; query recipients, deliveries and the status command.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Request/change identifier:** change_id `c02a48fe-bdf9-411f-8dfc-faec46bb13e4`, version 1, API status 202, API response time 2393 ms, recipient_count 10, queued 10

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
| 210 | 1 | 1 | c02a48fe | 04:29:56 |
| 211 | 2 | 1 | c02a48fe | 04:29:56 |
| 212 | 3 | 1 | c02a48fe | 04:29:57 |
| 213 | 4 | 1 | c02a48fe | 04:29:57 |
| 214 | 5 | 1 | c02a48fe | 04:29:57 |
| 215 | 6 | 1 | c02a48fe | 04:29:57 |
| 216 | 7 | 1 | c02a48fe | 04:29:57 |
| 217 | 8 | 1 | c02a48fe | 04:29:57 |
| 218 | 9 | 1 | c02a48fe | 04:29:57 |
| 219 | 10 | 1 | c02a48fe | 04:29:57 |

- PASS: current venue shown by GET /events = `South Campus - Room 204` (v1)
- PASS: 10 delivery records for 10 distinct recipients (expected 10 / 10)
- PASS: attendees 11-14 (not confirmed) have 0 delivery records and are not recipients
- PASS: API returned 202 in 2393 ms without waiting for delivery

## N02. Stop the notification process, accept a venue change, restart

**Prediction:** With the worker stopped the venue still changes (v1) and the change is recorded; 10 tasks are visible as pending (0 delivered); after restart all 10 get one delivery.

**Procedure:**
1. Reset state; make sure no worker is running.
2. `POST /events/{id}/venue` with `{"new_venue": "South Campus - Room 204"}`.
3. Run the status command to identify pending work.
4. Start the worker; wait; query recipients, deliveries and status again.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Change identifier:** `70a6e271-106a-48a2-8664-26cc701652a0` (v1), API status 202, queued 10

**State while worker is stopped:** event 2 venue = `South Campus - Room 204` (version 1), capacity 30, confirmed reservations = 10, venue changes recorded = 1, successful delivery records = 0


Status command output while the worker was stopped (`docs/evidence/venue_change/N02_status_before_restart.txt`):
```
change 70a6e271-106a-48a2-8664-26cc701652a0  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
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
change 70a6e271-106a-48a2-8664-26cc701652a0  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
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
| 220 | 1 | 1 | 70a6e271 | 04:30:10 |
| 221 | 2 | 1 | 70a6e271 | 04:30:10 |
| 222 | 3 | 1 | 70a6e271 | 04:30:10 |
| 223 | 4 | 1 | 70a6e271 | 04:30:10 |
| 224 | 5 | 1 | 70a6e271 | 04:30:10 |
| 225 | 6 | 1 | 70a6e271 | 04:30:10 |
| 226 | 7 | 1 | 70a6e271 | 04:30:10 |
| 227 | 8 | 1 | 70a6e271 | 04:30:10 |
| 228 | 9 | 1 | 70a6e271 | 04:30:10 |
| 229 | 10 | 1 | 70a6e271 | 04:30:11 |

- PASS: after restart: 10 delivery records for 10 distinct recipients (expected 10 / 10)

## N03. Deliver the same notification task more than once

**Prediction:** 10 deliveries exist after the first pass. Re-injecting the same 10 tasks plus 2 extra copies for attendee 3 (12 duplicate tasks) leaves exactly 10 delivery records; 12 duplicates are counted as suppressed.

**Procedure:**
1. Reset; start worker; accept the change; wait for 10 deliveries.
2. Publish duplicate copies of the same stream tasks directly to Redis (same change_id, same attendees).
3. Wait for the worker to drain the stream; count delivery rows per attendee.

**Starting state:** event 2 venue = `South Campus - Original Room` (version 0), capacity 30, confirmed reservations = 10, venue changes recorded = 0, successful delivery records = 0

**Change identifier:** `e96c9e38-ce69-4e87-b31a-61fc566fd776` (v1). First pass complete: 10 delivery records.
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
| 230 | 1 | 1 | e96c9e38 | 04:30:18 |
| 231 | 2 | 1 | e96c9e38 | 04:30:19 |
| 232 | 3 | 1 | e96c9e38 | 04:30:19 |
| 233 | 4 | 1 | e96c9e38 | 04:30:19 |
| 234 | 5 | 1 | e96c9e38 | 04:30:19 |
| 235 | 6 | 1 | e96c9e38 | 04:30:19 |
| 236 | 7 | 1 | e96c9e38 | 04:30:19 |
| 237 | 8 | 1 | e96c9e38 | 04:30:19 |
| 238 | 9 | 1 | e96c9e38 | 04:30:19 |
| 239 | 10 | 1 | e96c9e38 | 04:30:19 |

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

**Change 1:** `7b285e9b-5e84-44bc-a379-62a4842122fc` v1 (South Campus - Original Room -> South Campus - Room 204)
**Change 2:** `d893be0f-48cb-4aae-b3af-ef8a5331bcbb` v2 (South Campus - Room 204 -> South Campus - Room 310)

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
| 252 | 1 | 1 | 7b285e9b | 04:30:28 |
| 253 | 2 | 1 | 7b285e9b | 04:30:28 |
| 254 | 3 | 1 | 7b285e9b | 04:30:28 |
| 255 | 4 | 1 | 7b285e9b | 04:30:28 |
| 256 | 5 | 1 | 7b285e9b | 04:30:28 |
| 257 | 6 | 1 | 7b285e9b | 04:30:29 |
| 258 | 7 | 1 | 7b285e9b | 04:30:29 |
| 259 | 8 | 1 | 7b285e9b | 04:30:29 |
| 260 | 9 | 1 | 7b285e9b | 04:30:29 |
| 261 | 10 | 1 | 7b285e9b | 04:30:29 |
| 262 | 1 | 2 | d893be0f | 04:30:31 |
| 263 | 2 | 2 | d893be0f | 04:30:31 |
| 264 | 3 | 2 | d893be0f | 04:30:31 |
| 265 | 4 | 2 | d893be0f | 04:30:31 |
| 266 | 5 | 2 | d893be0f | 04:30:31 |
| 267 | 6 | 2 | d893be0f | 04:30:31 |
| 268 | 7 | 2 | d893be0f | 04:30:32 |
| 269 | 8 | 2 | d893be0f | 04:30:32 |
| 270 | 9 | 2 | d893be0f | 04:30:32 |
| 271 | 15 | 2 | d893be0f | 04:30:32 |

`GET /attendees/3/notifications`:
```
[
  {
    "change_id": "7b285e9b-5e84-44bc-a379-62a4842122fc",
    "event_id": 2,
    "venue_version": 1,
    "message": "[SIMULATED] 'Miami Heat Fan Watch Party' moved to South Campus - Room 204 (venue change v1, change 7b285e9b-5e84-44bc-a379-62a4842122fc)",
    "delivered_at": "2026-12-11 04:30:28",
    "is_latest": false
  },
  {
    "change_id": "d893be0f-48cb-4aae-b3af-ef8a5331bcbb",
    "event_id": 2,
    "venue_version": 2,
    "message": "[SIMULATED] 'Miami Heat Fan Watch Party' moved to South Campus - Room 310 (venue change v2, change d893be0f-48cb-4aae-b3af-ef8a5331bcbb)",
    "delivered_at": "2026-12-11 04:30:31",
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

**Change identifier:** `8dcc1197-430e-427f-8efa-6c7772579c29` (v1). Worker exit code after the simulated crash: 1

Status after the crash (`docs/evidence/venue_change/N05_status_after_crash.txt`):
```
change 8dcc1197-430e-427f-8efa-6c7772579c29  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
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
change 8dcc1197-430e-427f-8efa-6c7772579c29  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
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
| 272 | 1 | 1 | 8dcc1197 | 04:30:48 |
| 274 | 2 | 1 | 8dcc1197 | 04:30:53 |
| 275 | 3 | 1 | 8dcc1197 | 04:30:53 |
| 276 | 4 | 1 | 8dcc1197 | 04:30:53 |
| 277 | 5 | 1 | 8dcc1197 | 04:30:53 |
| 278 | 6 | 1 | 8dcc1197 | 04:30:53 |
| 279 | 7 | 1 | 8dcc1197 | 04:30:53 |
| 280 | 8 | 1 | 8dcc1197 | 04:30:53 |
| 281 | 9 | 1 | 8dcc1197 | 04:30:53 |
| 282 | 10 | 1 | 8dcc1197 | 04:30:53 |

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

**Change identifier:** `77ff919c-547a-4821-aaf7-644cfe01b2ac`; API status 202; notification_work = `recorded_but_not_queued: Redis unavailable; the notification process will publish it during recovery`

Status while Redis was down:
```
change 77ff919c-547a-4821-aaf7-644cfe01b2ac  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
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
change 77ff919c-547a-4821-aaf7-644cfe01b2ac  event 2 (Miami Heat Fan Watch Party)  v1  [LATEST]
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
| 283 | 1 | 1 | 77ff919c | 04:31:59 |
| 284 | 2 | 1 | 77ff919c | 04:31:59 |
| 285 | 3 | 1 | 77ff919c | 04:31:59 |
| 286 | 4 | 1 | 77ff919c | 04:31:59 |
| 287 | 5 | 1 | 77ff919c | 04:31:59 |
| 288 | 6 | 1 | 77ff919c | 04:31:59 |
| 289 | 7 | 1 | 77ff919c | 04:31:59 |
| 290 | 8 | 1 | 77ff919c | 04:31:59 |
| 291 | 9 | 1 | 77ff919c | 04:31:59 |
| 292 | 10 | 1 | 77ff919c | 04:31:59 |

- PASS: recovery delivered 10 records for 10 attendees (expected 10 / 10)

## Summary

21 of 21 checks passed.
