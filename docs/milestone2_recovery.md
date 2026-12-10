# Milestone 2 — Recovery Testing

## Objective
Verify that the reservation system can recover pending work when the processor stops and restarts.

## Starting State
PostgreSQL and Redis are running in Docker containers. The FastAPI application and reservation processor are separate processes.

## Prediction
If the processor stops while requests are waiting in Redis Streams, those requests should remain available. After restarting the processor, pending work should be processed.

## Procedure
1. Start the API and reservation processor.
2. Stop the reservation processor while leaving Redis and the API running.
3. Submit reservation requests.
4. Check the reservation status while the processor is stopped.
5. Restart the processor.
6. Check the final reservation statuses and reservation IDs.
7. Verify that processing the same request again does not create another confirmed reservation.

## Actual Results
Record the actual pending request count while the processor is stopped.

Record the final request statuses after restarting the processor.

Record the reservation IDs and confirm that duplicate processing did not create additional confirmed reservations.

## Database Commit and Redis Acknowledgment
The database transaction should commit before the Redis message is acknowledged.

This ordering ensures that the message is not acknowledged before the database changes are saved.

If the processor crashes after the database commit but before acknowledging the message, Redis may deliver the message again. Idempotency checks and database constraints should prevent an additional confirmed reservation.

## Conclusion
The recovery test evaluates whether queued requests survive processor interruption and whether duplicate message delivery can be handled safely.

### Worker Recovery Implementation

The reservation processor uses a Redis consumer group named reservation_processors and a consumer named processor_1.

The original worker read only new messages using the Redis Stream ID `>`. This meant previously delivered but unacknowledged messages were not automatically retrieved after restarting the processor.

I updated the worker to check for pending messages using the ID `0` before requesting new messages using `>`.

This allows the same consumer to resume processing its previously delivered, unacknowledged messages after a restart.

### Transaction and Acknowledgment Order

The processor first creates the reservation in PostgreSQL, then updates the reservation request status. Only after these database operations succeed does it acknowledge the Redis message using XACK.

The database commit must happen before the Redis acknowledgment. If the processor crashes after the database commit but before acknowledgment, the message may be processed again. Idempotency checks and database constraints help prevent duplicate confirmed reservations.

The reservation and request-status updates are separate database operations, so they are not one atomic transaction. A failure between them can temporarily leave the request record out of sync with the reservation record.