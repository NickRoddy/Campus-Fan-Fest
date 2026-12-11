# Milestone 2 — Requirement 9: Processor Recovery Test

## Objective
Verify that reservation requests are preserved and processed after the reservation worker experiences downtime.

## Test Procedure
1. Stopped the reservation processor.
2. Submitted two reservation requests while the processor was offline.
3. Verified that both requests remained pending in PostgreSQL.
4. Verified that both messages remained unread in the Redis Stream.
5. Restarted the reservation processor.
6. Used Redis `XREADGROUP` to deliver the queued messages to the consumer.
7. Verified that both requests were processed successfully in PostgreSQL.
8. Checked Redis pending messages using `XPENDING`.

## Results

| Attendee ID | Reservation ID | Final Status |
|---|---:|---|
| 15021 | 15019 | Confirmed |
| 15022 | 15020 | Confirmed |

Redis reported a pending message count of **0**, confirming that all delivered messages were acknowledged.

## Conclusion
The recovery test was successful. Reservation requests remained stored in Redis during processor downtime and were processed after the worker became available again. Both reservations were confirmed, and no unacknowledged messages remained.

**Note:** Redis `XREADGROUP` was used manually to deliver the queued messages before the Python worker processed them.
![alt text](image.png)
![alt text](image-2.png)
