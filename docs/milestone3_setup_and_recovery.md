\# Milestone 3 — Setup and Recovery Documentation



\## Fresh Installation



1\. Copy `.env.example` to `.env`:



&#x20;  ```powershell

&#x20;  Copy-Item .env.example .env

&#x20;  ```



2\. Edit `.env` and replace the PostgreSQL password placeholder.



3\. Start PostgreSQL and Redis:



&#x20;  ```powershell

&#x20;  docker compose up -d

&#x20;  ```



4\. Create and activate the Python virtual environment:



&#x20;  ```powershell

&#x20;  python -m venv venv

&#x20;  .\\venv\\Scripts\\Activate.ps1

&#x20;  ```



5\. Install dependencies:



&#x20;  ```powershell

&#x20;  pip install -r requirements.txt

&#x20;  ```



6\. Initialize the database:



&#x20;  ```powershell

&#x20;  python -m app.database.init\_db

&#x20;  ```



7\. Load the demonstration events and attendees:



&#x20;  ```powershell

&#x20;  Get-Content app\\database\\seed.sql -Raw | docker exec -i campus\_postgres psql -U campus\_admin -d campus\_fanfest

&#x20;  ```



The seed file inserts three fictional demonstration events and 20 fictional attendees. It is safe to run more than once. Database IDs are automatically assigned.



\## Start the Application



Open two separate PowerShell terminals in the project directory.



\*\*Terminal 1 — FastAPI:\*\*



```powershell

python -m uvicorn app.api.main:app --reload --port 8000

```



\*\*Terminal 2 — Reservation processor:\*\*



```powershell

python -m app.processor.worker

```



The web interface is available at http://127.0.0.1:8000/.



API documentation is available at http://127.0.0.1:8000/docs.



Health check: http://127.0.0.1:8000/health.



\## Testing



Basic database connection test:



```powershell

python test\_db.py

```



Event availability test:



```powershell

python test\_availability.py

```



Other root-level scripts include `test\_reservation.py`, `test\_rollback.py`, and `test\_concurrency.py`. These can modify database records and should be reviewed before execution.



The larger Milestone 2 concurrency, transaction, query, indexing, and recovery experiments are documented in the other Milestone 2 reports.



\## Milestone 3 — Redis Replication



A temporary Redis replica was used to test synchronization, disconnection, reconnection, catch-up, and primary failure.



The experiment demonstrated replication but did not demonstrate automatic failover.



See `milestone3\_replication\_report.md`.



\## Milestone 3 — Incident Recovery



A reservation-processing interruption was simulated after the database reservation was committed but before the request status was updated and the Redis message acknowledged.



After the processor restarted, the pending message was processed again. Database idempotency prevented a duplicate reservation.



The test verified recovery for a message assigned to the same consumer. Automatic reassignment of messages from another failed consumer is not implemented.



See `milestone3\_incident\_recovery\_report.md`.



\## Stop the Application



1\. Press `Ctrl + C` in the API terminal.

2\. Press `Ctrl + C` in the processor terminal.

3\. Stop the Docker services:



&#x20;  ```powershell

&#x20;  docker compose stop

&#x20;  ```



To remove containers while preserving persistent data:



```powershell

docker compose down

```



\## Destructive Reset



\*\*WARNING: This deletes the PostgreSQL and Redis named volumes and all stored data.\*\*



Stop the API and processor, then execute:



```powershell

docker compose down -v

docker compose up -d

python -m app.database.init\_db

Get-Content app\\database\\seed.sql -Raw | docker exec -i campus\_postgres psql -U campus\_admin -d campus\_fanfest

```



Wait for the containers to become healthy before initializing the database.



\## Supporting Reports



\- `architecture.md`

\- `milestone2\_test\_report.md`

\- `milestone2\_recovery\_report.md`

\- `milestone2\_index\_report.md`

\- `milestone2\_query\_report.md`

\- `milestone3\_replication\_report.md`

\- `milestone3\_incident\_recovery\_report.md`

