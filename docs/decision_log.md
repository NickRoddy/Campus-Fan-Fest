\# Campus Fan Fest — Project Decision Log



\*\*Project:\*\* Campus Fan Fest

\*\*Course:\*\* CYB3023

\*\*Final commit:\*\* `17bc685`



This document records the major technical and architectural decisions made during development.



| Decision | Reason | Trade-off / limitation |

|---|---|---|

| Use FastAPI for the API | Provides a lightweight Python framework for HTTP endpoints and request validation. | Requires a separate background worker for asynchronous processing. |

| Use PostgreSQL for persistent data | Provides relational tables, constraints, transactions, and row-level locking. | Requires database configuration and connection management. |

| Use Redis Streams for request processing | Allows reservation requests to be queued and processed asynchronously by workers. | Requires message acknowledgment and recovery handling. |

| Separate API and worker responsibilities | Keeps HTTP request handling separate from database reservation processing. | Adds another process that must be started and monitored. |

| Use PostgreSQL row-level locking | Prevents concurrent requests from exceeding event capacity. | Requests for the same event may wait while another transaction holds the lock. |

| Enforce unique attendee emails | Prevents duplicate attendee records using the same email address. | Email changes require updating an existing record. |

| Enforce unique attendee/event reservations | Prevents the same attendee from reserving the same event more than once. | A cancelled reservation would require an explicit policy before allowing another reservation. |

| Use UUID idempotency keys | Helps identify repeated reservation requests and avoid duplicate processing. | Clients must retain and reuse the same key when retrying a request. |

| Use Docker Compose | Makes PostgreSQL and Redis easier to start and configure consistently. | Requires Docker Desktop or a compatible Docker environment. |

| Use environment variables for configuration | Keeps database credentials outside committed application configuration. | Each installation must create and configure its own `.env` file. |

| Provide fictional seed data | Makes demonstrations and fresh installations easier without relying on real attendee information. | Seed data is illustrative rather than production data. |

| Test Redis replication with a temporary replica | Demonstrates replication behavior, reconnection, and limitations without changing the main application deployment. | The experiment does not provide automatic failover or production high availability. |

| Document recovery limitations | Makes the difference between tested recovery behavior and unimplemented automatic recovery clear. | Recovery still requires operational intervention in certain failure scenarios. |



\## Scope and Design Principles



The project prioritizes data integrity, asynchronous processing, concurrency control, reproducible setup, and documented recovery behavior.



The implementation does not claim to provide automatic Redis failover, distributed PostgreSQL transactions, or physically distributed database fragmentation. These limitations are documented in the architecture and Milestone 3 reports.


## Add-on 2 Decisions — Venue Changes and Notifications

| Decision | Reason | Trade-off / limitation |
|---|---|---|
| Store the frozen recipient set in PostgreSQL (`venue_change_recipients`) when the change is accepted | The system can always explain who should have been notified, even if Redis loses the tasks | Recipients are fixed at acceptance; later cancellations are not retracted |
| Commit the change and recipients first, publish to Redis afterward | The organizer does not wait for deliveries and a Redis outage cannot lose the change | Not atomic across PostgreSQL and Redis; closed by a recovery sweep (`enqueued_at IS NULL`) |
| Use a Redis Stream with a consumer group (same pattern as the reservation processor) | Unacknowledged tasks survive worker crashes and can be replayed | At-least-once delivery, so duplicates must be handled |
| `UNIQUE (change_id, attendee_id)` + `INSERT ... ON CONFLICT DO NOTHING` for deliveries | The database enforces one successful delivery per attendee per change regardless of retries or worker count | Counts duplicates only; does not make a real external send idempotent |
| XACK only after the PostgreSQL commit | A crash between delivery and ack causes a harmless retry instead of lost work | The retry always happens once after such a crash |
| Per-event `version` plus `events.venue_version` | Distinguishes an older notification from the latest and makes a second change a separate key | Version is per event, not global |
| Notification worker as a separate process (`python -m app.notifier.worker`) | Independent failure and restart from the API and reservation processor | Needs its own supervision; not yet a separate Docker service |
| Simulated delivery = a database row | Meets the assignment without a paid provider or real contact data | Cannot demonstrate exactly-once delivery to a real person |
| Test hooks (`NOTIFIER_CRASH_AFTER_DELIVERY`, `NOTIFIER_FAIL_ATTENDEES`, `NOTIFIER_TASK_DELAY`) in the worker, off by default | Makes N05 and failure handling reproducible | Test-only code paths exist in the worker |
