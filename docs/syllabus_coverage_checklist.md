\# CYB3023 — Syllabus Coverage Checklist



\*\*Project:\*\* Campus Fan Fest  

\*\*Repository:\*\* https://github.com/NickRoddy/Campus-Fan-Fest  

\*\*Final commit:\*\* `17bc685`



| Course topic | Explanation | Implementation / experiment location | Evidence location |

|---|---|---|---|

| Distributed processing and networking | The system separates API request handling from background reservation processing. FastAPI communicates with Redis, and workers communicate with PostgreSQL. | `app/api/`, `app/processor/`, `docker-compose.yml` | `docs/architecture.md`, `docs/milestone2\_test\_report.md` |

| DBMS architecture and client-server systems | PostgreSQL operates as a database server accessed by the Python application through a database client connection. | `app/database/`, `docker-compose.yml` | `docs/architecture.md`, `docs/milestone3\_setup\_and\_recovery.md` |

| Transparency | The API provides a consistent reservation interface without requiring clients to interact directly with Redis or PostgreSQL. Full distribution transparency is not implemented. | `app/api/`, `app/processor/` | `docs/architecture.md` |

| Database design and integrity constraints | Relational tables, primary keys, foreign keys, unique constraints, and checks protect reservation data. | `app/database/schema.sql` | `docs/architecture.md`, `docs/milestone2\_test\_report.md` |

| Fragmentation and allocation | Campus-based views demonstrate how records can be logically separated by campus. These are views, not physically distributed database fragments. | SQL views and campus queries | `docs/milestone2\_query\_report.md`, `docs/milestone2\_queries.sql` |

| Query-processing objectives and relational algebra | SQL queries demonstrate filtering, joins, aggregation, and retrieval of reservation and event information. | `docs/milestone2\_queries.sql` | `docs/milestone2\_query\_report.md` |

| Query-processing layers, decomposition, and localization | The project uses SQL queries and database execution plans to examine query behavior and index effectiveness. It does not implement a distributed query optimizer or full decomposition/localization engine. | `docs/milestone2\_index.sql`, `docs/milestone2\_index\_report.md` | `docs/milestone2\_index\_evidence.txt`, `docs/milestone2\_index\_report.md` |

| Transactions | Reservation creation uses database transactions to protect related operations and prevent partial reservation inserts. | `app/database/reservations.py` | `docs/milestone2\_test\_report.md`, `docs/milestone2\_recovery\_report.md` |

| Concurrency-control algorithms | Concurrent reservation requests use PostgreSQL row-level locking to prevent overbooking when multiple requests compete for limited capacity. | `app/database/reservations.py`, concurrency test scripts | `docs/milestone2\_test\_report.md` |

| Distributed reliability and replication | Redis persistence and a temporary Redis replica were tested. The experiment examined replication recovery and the absence of automatic failover. | Redis configuration and replication experiment | `docs/milestone3\_replication\_report.md` |

| Heterogeneous multi-database systems | The application integrates PostgreSQL for persistent relational data and Redis for message-stream processing. This is an integration of different data technologies, not a full heterogeneous distributed database federation. | `docker-compose.yml`, `app/` | `docs/architecture.md` |

| NoSQL configuration | Redis is configured as a NoSQL data store using Redis Streams and consumer groups to queue and process reservation requests. | `docker-compose.yml`, `app/processor/`, Redis stream configuration | `docs/milestone3\_replication\_report.md`, `docs/architecture.md` |

| Web and mobile client access | FastAPI exposes HTTP endpoints and a web interface for event availability and reservation requests. A dedicated mobile application was not developed. | `app/api/` | `README.md`, `docs/architecture.md` |



\## Coverage Notes



\- The project demonstrates distributed application components using FastAPI, Redis, and PostgreSQL.

\- PostgreSQL provides relational persistence and transaction management.

\- Redis Streams provides asynchronous request processing through consumer groups.

\- Redis replication was experimentally tested; automatic failover was not implemented.

\- Campus views demonstrate logical grouping, not physical distributed fragmentation.

\- The project does not implement a distributed transaction coordinator or a distributed query optimizer.

\- Mobile-specific application development was outside the implemented scope.


## Add-on 2 — Venue Changes and Background Notifications

| Course topic | Explanation | Implementation / experiment location | Evidence location |
|---|---|---|---|
| Asynchronous processing | The organizer's venue change returns once it is recorded and queued; a separate worker delivers notifications in the background. | `app/api/main.py`, `app/notifier/worker.py`, `app/messaging/venue_notifications.py` | N01, N02 in `docs/venue_change_experiment_results.md` |
| Heterogeneous integration | PostgreSQL (durable state), Redis Streams (work transport) and a separate process cooperate through a defined message contract. | `docs/venue_change_notifications.md` sections 1 and 3 | `docs/venue_change_notifications.md`, `docs/architecture.md` section 9 |
| Reliability and recovery | Recipients and pending work are persisted before publishing; unacknowledged and unpublished tasks are recovered after worker or Redis interruption. | `app/notifier/worker.py` (`recover`, pending-entry replay), `app/database/venue_changes.py` | N02, N05, N06; `docs/evidence/venue_change/` |
| Duplicate handling / idempotency | `UNIQUE (change_id, attendee_id)` with `ON CONFLICT DO NOTHING` allows at most one successful delivery record per attendee per change; version-bearing keys keep a second change separate. | `app/database/add_venue_changes.sql`, `app/database/venue_changes.py` (`record_delivery`) | N03, N04, N05 |
| Consistency across separate systems | Documents that PostgreSQL and Redis do not commit atomically, how the gap is closed (recovery sweep), and what remains. | `docs/venue_change_notifications.md` section 4 | N06 |
| Transparency and client accuracy | Clients see the current venue and can tell older notifications from the latest without knowing about Redis or the worker. | `GET /events`, `GET /attendees/{id}/notifications`, `app/templates/index.html` | N04 |
