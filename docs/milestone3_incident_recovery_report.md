# Milestone 3 — Processing Interruption and Recovery Report

## 1. Objective

Demonstrate that Campus Fan Fest can recover from a processing interruption occurring after a reservation has been committed to PostgreSQL but before the reservation request is updated and the Redis message is acknowledged.

## 2. Test Environment

- API: FastAPI running locally through Uvicorn.
- Database: PostgreSQL 17 running in Docker.
- Message broker: Redis 7 running in Docker.
- Processor: Python reservation worker.
- Redis stream: `reservations`.
- Consumer group: `reservation_processors`.
- Consumer: `processor_1`.

## 3. Test Scenario

A fictional attendee submitted a reservation request while the reservation worker was stopped.

- Attendee ID: 15024
- Event ID: 3
- Event: WWE History Night: Ric Flair Career Discussion
- Idempotency key: `a7d6c8e1-4f32-49b0-91d5-2e8f6c3a701b`

The API accepted the request and returned a pending status.

Redis confirmed that one message was waiting to be processed.

## 4. Simulated Processing Interruption

The test manually delivered the Redis message to `processor_1` and executed the database reservation operation.

PostgreSQL committed the reservation successfully:

- Redis message ID: `1796938982287-0`
- Reservation ID: `15022`
- Database reservation status: `confirmed`

The simulation deliberately skipped the subsequent `update_reservation_request()` and Redis `XACK` operations.

This reproduced a partial processing failure in which the database transaction succeeded but message processing did not finish.

## 5. Evidence of Partial Failure

PostgreSQL showed:

| Field | Value |
|---|---|
| Attendee ID | 15024 |
| Event ID | 3 |
| Request status | pending |
| Request reservation ID | NULL |
| Actual reservation ID | 15022 |
| Reservation status | confirmed |

Redis `XPENDING` reported:

- Pending messages: 1
- Message ID: `1796938982287-0`
- Assigned consumer: `processor_1`
- Delivery count: 1

These results confirmed that the reservation existed while the request remained pending and the Redis message remained unacknowledged.

## 6. Recovery Procedure

The reservation worker was restarted using:

`python -m app.processor.worker`

The worker checked for previously delivered but unacknowledged messages assigned to `processor_1` before reading new messages.

It recovered the pending message and called `create_reservation()` again using the original idempotency key.

The database function recognized the existing reservation and returned its existing confirmed status instead of inserting another reservation.

The worker then updated the reservation request and acknowledged the Redis message.

Worker output:

`Processed request 49a581de-01ce-4ea2-ae2a-fdde14c9adf7: confirmed`

## 7. Final Verification

PostgreSQL confirmed:

| Field | Final result |
|---|---|
| Attendee ID | 15024 |
| Event ID | 3 |
| Request status | confirmed |
| Reservation ID | 15022 |
| Reservation count | 1 |

Redis `XPENDING` returned zero pending messages.

## 8. Conclusion

The interruption and recovery test demonstrated that Campus Fan Fest can safely recover from a partial processing failure.

The PostgreSQL reservation remained committed even though the request update and Redis acknowledgment had not occurred. When the worker restarted, it recovered the pending message and reused the existing reservation through the idempotency check.

No duplicate reservation was created.

This test demonstrates idempotent message processing and recovery from an interrupted workflow. It also demonstrates why database transactions, idempotency keys, and Redis message acknowledgments must work together in a distributed application.

**Limitation:** The test used one consumer and recovered a message assigned to that same consumer. Recovery of messages assigned to a different failed consumer would require additional message-claiming logic, such as Redis `XAUTOCLAIM` or `XCLAIM`.