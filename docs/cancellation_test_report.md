# Cancellation and Seat Recovery Test Report

## Overview
This report documents validation of reservation cancellation, seat recovery, duplicate request handling, invalid reservation handling, and database failure recovery.

## Test Results

| Test | Description | Expected Result | Actual Result |
|---|---|---|---|
| T10 | Cancel confirmed reservation 15022 | Status becomes cancelled and one seat is released | PASS |
| T11 | Cancel reservation 15022 again | Already-cancelled response; no additional seat released | PASS |
| T12 | Cancel unknown reservation 999999 | HTTP 404; no capacity change | PASS |
| T13 | Cancel rejected reservation 15018 | HTTP 409; reservation remains rejected | PASS |
| T14 | Attempt cancellation while PostgreSQL is unavailable | Request fails; reservation remains unchanged after recovery | PASS |

## Database Evidence

- Reservation 15022 changed to `cancelled`.
- A repeated cancellation was recorded as `already_cancelled`.
- Unknown reservation 999999 was recorded as `not_found`.
- Rejected reservation 15018 was recorded as `not_confirmed`.
- Reservation 15021 remained `confirmed` after PostgreSQL was restarted.
- Event 3 capacity was 16, with 4 confirmed reservations and 12 available seats after cancellation.

## Cancellation History

The `cancellation_requests` table preserves successful and rejected cancellation attempts, including their request timestamps and outcomes.

The database-outage attempt was not recorded because PostgreSQL was unavailable during that request. After recovery, the original reservation remained confirmed.

## Conclusion

All five cancellation test scenarios were exercised successfully. Confirmed reservations can be cancelled, repeated cancellation does not release additional capacity, invalid and non-confirmed reservations are rejected, and database unavailability does not partially change reservation state.
