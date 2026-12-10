# Milestone 2 — Query Processing and Horizontal Fragmentation

## 1. Filtering and Join Query

The first query joins the attendees, reservations, and events tables. It filters the results to show only confirmed reservations for North Campus events. This allows the system to identify which attendees have successfully reserved seats for events at that campus.

## 2. Aggregate Query

The second query uses COUNT, GROUP BY, and a LEFT JOIN to calculate the number of confirmed reservations and remaining seats for each event. Events without reservations are still included in the report.

## 3. Relational Algebra

The first query can be represented using relational algebra:

- Selection (σ): Select only North Campus events and confirmed reservations.
- Join (⋈): Connect attendees to reservations and reservations to events using their keys.
- Projection (π): Return only attendee information, event information, reservation ID, and status.

The operations can be represented as:

π attendee_id, full_name, email, event_name, campus, reservation_id, status

(σ campus = 'North Campus' AND status = 'confirmed'

(Attendees ⋈ Reservations ⋈ Events))

## 4. Horizontal Fragmentation

The events table is horizontally fragmented into two logical views:

- events_north contains North Campus events.
- events_south contains South Campus events.

Both fragments reside on the same PostgreSQL database instance. This is local logical fragmentation, not physical distribution across separate database servers.

The fragments are disjoint because an event cannot belong to both campus views. They are collectively complete for events assigned to either North Campus or South Campus.

The all_campus_events view reconstructs the original event records using UNION ALL.

## 5. Results

The SQL scripts were executed against the Campus Fan Fest database. The campus-specific query retrieves events from one fragment, while the reconstruction query combines both fragments. The INTERSECT and EXCEPT checks are used to verify disjointness and completeness. Record the actual results from your PostgreSQL output below.

## Actual Query Results

The filtering and join query returned five confirmed reservations for North Campus events.

The aggregate query returned five events:
- Event 1: 2 confirmed reservations, 47 seats remaining.
- Event 2: 2 confirmed reservations, 28 seats remaining.
- Event 3: 3 confirmed reservations, 13 seats remaining.
- Event 4: 1 confirmed reservation, 0 seats remaining.
- Event 6: 5 confirmed reservations, 0 seats remaining.

The initial two-fragment design identified two events assigned to Test Campus that were not included in the North and South Campus fragments. I corrected the design by adding a third logical fragment for Test Campus.

The corrected design uses three views: events_north, events_south, and events_test. The all_campus_events view reconstructs the complete event dataset using UNION ALL.

The initial query output confirmed that the North and South fragments did not overlap. The final verification checks will confirm that all three fragments are disjoint and collectively complete.

### Final Fragmentation Verification

The corrected horizontal fragmentation design uses three logical views: events_north, events_south, and events_test.

The verification queries returned zero rows for all three pairwise INTERSECT checks, proving that the fragments are disjoint.

The EXCEPT query also returned zero rows, proving that every event in the original events table appears in the reconstructed all_campus_events view.

The fragments contain five total event records: two North Campus events, one South Campus event, and two Test Campus events.

All fragments reside on the same PostgreSQL instance. This is local logical fragmentation.

## Allocation and Localization

The Campus Fan Fest application currently uses local logical horizontal fragmentation.

The North Campus, South Campus, and Test Campus event fragments are implemented as PostgreSQL views on the same database instance.

The application identifies the relevant event using its event ID. The event record contains a campus attribute that determines which logical fragment contains it.

In a future distributed deployment, each campus fragment could reside on a separate PostgreSQL database host. The application would route requests to the appropriate database based on the event's campus.

For example, North Campus requests would be directed to the North Campus database host, while South Campus requests would be directed to the South Campus database host.

This would distribute storage and query workloads across separate database servers instead of keeping all fragments on one instance.