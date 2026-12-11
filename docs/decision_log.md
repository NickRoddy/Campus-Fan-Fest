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

