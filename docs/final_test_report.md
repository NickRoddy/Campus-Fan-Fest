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





