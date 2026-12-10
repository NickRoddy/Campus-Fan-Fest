# Campus Fan Fest — Milestone 2 Testing Report

## 1. Introduction
Milestone 2 tested the reliability, concurrency control, transaction handling, and data processing capabilities of the Campus Fan Fest reservation system.

## 2. Concurrency Testing
- Submitted 20 overlapping reservation requests.
- Used an event with a capacity of 5 seats.
- 5 requests were confirmed.
- 15 requests were unavailable.
- No overbooking occurred.

## 3. Duplicate Request Testing
Tested duplicate reservation requests using idempotency keys and database constraints to prevent duplicate reservations.

## 4. Transaction Testing
Tested transaction rollback and commit behavior to verify that failed operations did not leave unintended database changes.

## 5. Invalid Request Testing
Tested requests involving invalid attendee IDs, invalid event IDs, and malformed input.

## 6. Query Processing
Tested filtering, joins, aggregate queries, and database views.

Supporting file: `milestone2_queries.sql`

## 7. Data Fragmentation
Created North Campus, South Campus, and Test Campus views. Verified completeness and disjointness of the fragments.

## 8. Index Performance
Created an index on `reservations(event_id)` and compared query execution plans before and after indexing.

The new index did not significantly improve execution time because an existing index already supported the query.

## 9. Processor Recovery
See `milestone2_recovery_report.md` for the recovery procedure and evidence.

## 10. Conclusion
Milestone 2 demonstrated that Campus Fan Fest can handle concurrent reservation requests, prevent duplicate reservations, maintain transaction integrity, process invalid requests, and recover queued reservation messages after processor downtime.