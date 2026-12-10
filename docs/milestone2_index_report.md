# Milestone 2 — Index Evaluation

## Objective
Evaluate whether an additional index improves reservation lookup performance.

## Dataset
The database contained:
- 10,020 attendees
- 10,013 reservations

10,000 fictional attendees and 10,000 rejected reservation records were generated for testing.

## Index
Created an additional B-tree index named `idx_reservations_event_id` on `reservations(event_id)`.

## Query
```sql
SELECT *
FROM reservations
WHERE event_id = 2;
```

## Before Index
PostgreSQL used the existing `idx_reservations_event_status` index.

- Planning time: 0.252 ms
- Execution time: 0.047 ms
- Rows returned: 2

## After Index
PostgreSQL used the newly created `idx_reservations_event_id` index.

- Planning time: 0.551 ms
- Execution time: 0.054 ms
- Rows returned: 2

## Evaluation
The additional index did not improve query execution time in this experiment. Execution time increased slightly from 0.047 ms to 0.054 ms.

The reason is that PostgreSQL already had an index named idx_reservations_event_status that supported filtering by event_id. The new index provided another possible access path, but did not produce a measurable performance improvement.

This demonstrates that adding indexes does not automatically improve performance. Existing indexes, table size, query selectivity, and the query planner influence which access path PostgreSQL selects.

The additional index remains available for event-based lookups, but its value should be evaluated against the storage and maintenance overhead it introduces.

## Index Justification

The event_id column was selected because reservation records are frequently searched by event. An index on this column can help PostgreSQL locate reservations associated with a specific event without scanning the entire table.

The index uses the B-tree structure, which supports efficient equality lookups.

## Conclusion

The experiment showed that the additional index did not improve execution time because PostgreSQL already had an existing index that supported the same filtering condition.

Although the new index was successfully created and used, its execution time was slightly higher in this test. This demonstrates the importance of evaluating existing indexes and actual query plans before adding new indexes.

The dataset contained 10,020 attendees and 10,013 reservations, providing a larger test dataset than the original application data.