\# Campus Fan Fest — Final System Test Report



\*\*Course:\*\* CYB3023  

\*\*Project:\*\* Campus Fan Fest  

\*\*Final Git commit:\*\* `17bc685`



\## 1. Purpose



This report summarizes the testing completed across Milestones 2 and 3. Testing focused on reservation correctness, concurrency, database integrity, asynchronous processing, persistence, replication, and recovery behavior.



\## 2. Reservation and API Testing



The application was tested for:

\- Event availability retrieval.

\- Reservation request submission.

\- Reservation status retrieval.

\- Invalid attendee and event identifiers.

\- Malformed request input.

\- Duplicate reservation prevention.

\- Idempotency-key handling.



The API returns a pending response when a reservation request is accepted for asynchronous processing. The background worker and database determine the final reservation outcome.



\## 3. Concurrency Testing



Twenty overlapping reservation requests were submitted against a test event with five available seats.



| Outcome | Result |

|---|---:|

| Confirmed reservations | 5 |

| Unavailable requests | 15 |

| Overbooked reservations | 0 |

| Pending or errored requests at completion | 0 |



PostgreSQL row-level locking protected event capacity during concurrent reservation processing.



\## 4. Transaction and Integrity Testing



Transaction tests examined rollback and commit behavior. Failed transactions were rolled back without retaining unintended reservation changes.



Database constraints were used to protect:

\- Unique attendee email addresses.

\- Unique attendee/event reservations.

\- Unique idempotency keys.

\- Valid reservation status values.

\- Positive event capacity.

\- Valid reservation attendee and event references.



\## 5. Query Processing and Index Testing



SQL testing covered filtering, joins, aggregation, campus-based views, and reservation data retrieval.



An index on `reservations(event\_id)` was evaluated. The experiment showed no significant execution-time improvement because an existing index already supported the tested query.



Supporting evidence:

\- `milestone2\_queries.sql`

\- `milestone2\_query\_report.md`

\- `milestone2\_index\_report.md`

\- `milestone2\_index\_evidence.txt`



\## 6. Processor Recovery Testing



Queued reservation requests were tested while workers were stopped. Messages were delivered and processed after worker activity resumed.



A separate incident experiment examined a partially completed reservation operation:

\- A reservation was committed to PostgreSQL.

\- The corresponding request status remained pending.

\- The message remained unacknowledged in Redis.

\- The worker replayed the pending message.

\- Idempotency prevented a duplicate reservation.

\- The request ultimately reached confirmed status.



The tested recovery behavior covers pending messages replayed by the same consumer. Automatic claiming of messages assigned to a different failed consumer was not implemented.



Supporting evidence: `milestone3\_incident\_recovery\_report.md`



\## 7. Redis Persistence and Replication



Redis persistence and replication were tested using a temporary replica.



The experiment verified:

\- Replication link establishment.

\- Replication of primary writes.

\- The effect of disconnecting the replica.

\- Synchronization after reconnection.

\- Data availability on the replica after primary shutdown.



The experiment also demonstrated that automatic failover was not configured. The replica did not independently promote itself to primary.



Supporting evidence: `milestone3\_replication\_report.md`



\## 8. Installation and Recovery Documentation



Fresh installation instructions, fictional seed data, service startup, testing, shutdown, and destructive reset procedures are documented.



Supporting files:

\- `README.md`

\- `milestone3\_setup\_and\_recovery.md`

\- `app/database/seed.sql`

\- `.env.example`



\## 9. Known Limitations



\- Redis replication was tested on the same Docker host.

\- Automatic Redis failover is not implemented.

\- PostgreSQL replication is not implemented.

\- Pending messages assigned to a different failed consumer require additional recovery handling.

\- The project does not implement distributed transactions or a distributed query optimizer.

\- Campus-based views are logical views, not physically distributed fragments.



\## 10. Overall Result



The completed tests demonstrate that Campus Fan Fest supports asynchronous reservation processing, protects event capacity under concurrent requests, maintains database integrity, and provides tested persistence and recovery behavior.



The experiments also identify limitations that would need to be addressed before deploying the system as a production high-availability service.


---

## 11. Add-on 2 — Venue Change Notification Experiments (N01–N06)

Design, data model, message contract and limitations: `docs/venue_change_notifications.md`.
Full step-by-step records (prediction, procedure, starting state, recipient tables, delivery records, status output): `docs/venue_change_experiment_results.md`.
Re-run with `python test_venue_notifications.py --yes`. Change identifiers, recipient tables and delivery records for each run are listed in the results file, which the script regenerates on every run.

All experiments use the **Miami Heat Fan Watch Party** (event 2) and fictional attendees. Starting state each time: venue `South Campus - Original Room` (version 0), attendees 1–10 `confirmed`, attendees 11–14 `cancelled`/`rejected`/`pending`/`unavailable`, no venue changes. Venue changes were submitted through `POST /events/2/venue`; notifications were processed by the separate worker through Redis.

| Test | Prediction | Actual result | Change identifier(s) | Recipients / deliveries | Result |
|---|---|---|---|---|---|
| N01 | Venue becomes Room 204 (v1) at once; attendees 1–10 each get one delivery; 11–14 get none | API returned 202 after recording and queueing, without waiting for deliveries (about 2 s on the test machine); `GET /events` showed Room 204 v1; 10 delivery rows for 10 attendees; 0 for 11–14 | `docs/venue_change_experiment_results.md`, section N01 | 10 / 10 | PASS |
| N02 | Worker stopped: change recorded, 10 pending, 0 delivered; after restart 10 delivered | Status command showed pending=10, delivered=0 while stopped; after starting the worker, 10 deliveries | `docs/venue_change_experiment_results.md`, section N02 | 10 / 10 | PASS |
| N03 | 12 duplicate tasks (attendees 1–10 plus 2 extra for attendee 3) create no extra delivery rows | Still 10 rows; attendee 3 had 1 row after 3 copies of its task; 12 duplicates counted as suppressed | `docs/venue_change_experiment_results.md`, section N03 | 10 / 10 | PASS |
| N04 | Second change gets its own id/version 2 and its own notifications; v1 shown as older | each change has its own identifier (listed under N04 in the results file); 10 rows each (20 total); attendee 10 (cancelled between changes) only got v1, attendee 15 (confirmed between changes) only v2; v1 `is_latest=false`, v2 `is_latest=true` | two changes, see section N04 | 10 + 10 / 10 + 10 | PASS |
| N05 | Crash after delivery commit, before XACK: 1 delivery, 9 pending; after restart 10 deliveries, no extra row | After crash: delivered=1, pending=9, 1 unacknowledged task; after restart attendee 1's task was seen again and suppressed (1), the others delivered; 10 rows, 0 unacknowledged | `docs/venue_change_experiment_results.md`, section N05 | 10 / 10 | PASS |
| N06 (supplemental) | Redis down: change still recorded, 10 recipients not yet in Redis; recovery republishes and delivers | API returned 202 `recorded_but_not_queued`; status showed 10 not yet in Redis; after Redis + worker restart the startup recovery delivered 10 | `docs/venue_change_experiment_results.md`, section N06 | 10 / 10 | PASS |

### Evidence index

| Evidence | Location |
|---|---|
| Experiment records, recipient tables, delivery records | `docs/venue_change_experiment_results.md` |
| Worker logs (DELIVERED / DUPLICATE / crash / recovery lines) | `docs/evidence/venue_change/N0x_notifier.log` |
| Status command output | `docs/evidence/venue_change/N01_status_command.txt`, `N02_status_before_restart.txt`, `N02_status_after_restart.txt`, `N03_status_command.txt`, `N04_status_command.txt`, `N05_status_after_crash.txt`, `N05_status_after_restart.txt`, `N06_status_redis_down.txt`, `N06_status_after_recovery.txt` |
| Experiment script | `test_venue_notifications.py` |

### What these tests show and do not show

They show that an accepted venue change and its recipient set are durable, that unpublished or unacknowledged work is recovered, and that PostgreSQL never holds more than one successful delivery record per attendee per change. They do **not** show delivery through a real email or text provider, exactly-once delivery to a person, or behavior when reservations change while recipients are being selected. Reservations were inserted directly into PostgreSQL for a known starting state rather than through the reservation API. See `docs/venue_change_notifications.md` section 4 for the full list of limitations.
