"""Database operations for venue changes and notification work.

PostgreSQL is the source of truth. Redis only carries work.
"""
import uuid

from app.database.db import get_connection


class EventNotFound(Exception):
    pass


class VenueUnchanged(Exception):
    pass


def change_venue(event_id, new_venue):
    """Record a venue change and freeze its recipient set in ONE transaction.

    Nothing is sent to Redis here. If this function returns, the change and
    the list of attendees who must be told are durable.
    """
    change_id = uuid.uuid4()

    with get_connection() as connection:
        with connection.cursor() as cursor:
            # Serialise venue changes for this event (also blocks the
            # reservation worker, which locks the same row).
            cursor.execute(
                """
                SELECT event_name, COALESCE(venue, campus || ' - Original Room'), venue_version
                FROM events WHERE event_id = %s FOR UPDATE;
                """,
                (event_id,),
            )
            event = cursor.fetchone()
            if event is None:
                raise EventNotFound()

            event_name, old_venue, old_version = event
            if old_venue == new_venue:
                raise VenueUnchanged()

            version = old_version + 1

            cursor.execute(
                """
                INSERT INTO venue_changes
                    (change_id, event_id, version, previous_venue, new_venue)
                VALUES (%s, %s, %s, %s, %s);
                """,
                (change_id, event_id, version, old_venue, new_venue),
            )
            cursor.execute(
                "UPDATE events SET venue = %s, venue_version = %s WHERE event_id = %s;",
                (new_venue, version, event_id),
            )

            # Recipients = confirmed reservations at this moment.
            cursor.execute(
                """
                INSERT INTO venue_change_recipients
                    (change_id, attendee_id, reservation_id)
                SELECT %s, attendee_id, reservation_id
                FROM reservations
                WHERE event_id = %s AND status = 'confirmed'
                ORDER BY attendee_id;
                """,
                (change_id, event_id),
            )
            recipient_count = cursor.rowcount

            cursor.execute(
                "UPDATE venue_changes SET recipient_count = %s WHERE change_id = %s;",
                (recipient_count, change_id),
            )

    return {
        "change_id": str(change_id),
        "event_id": event_id,
        "event_name": event_name,
        "version": version,
        "previous_venue": old_venue,
        "new_venue": new_venue,
        "recipient_count": recipient_count,
    }


def get_unenqueued_tasks(min_age_seconds=0, change_id=None):
    """Pending recipients whose task was never published to Redis."""
    query = """
        SELECT c.change_id, c.event_id, c.version, c.previous_venue,
               c.new_venue, r.attendee_id
        FROM venue_change_recipients r
        JOIN venue_changes c ON c.change_id = r.change_id
        WHERE r.status = 'pending'
          AND r.enqueued_at IS NULL
          AND c.created_at <= CURRENT_TIMESTAMP - make_interval(secs => %s)
    """
    params = [min_age_seconds]
    if change_id is not None:
        query += " AND c.change_id = %s"
        params.append(change_id)
    query += " ORDER BY c.created_at, r.attendee_id;"

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            return [
                {
                    "change_id": str(row[0]),
                    "event_id": row[1],
                    "version": row[2],
                    "previous_venue": row[3],
                    "new_venue": row[4],
                    "attendee_id": row[5],
                }
                for row in cursor.fetchall()
            ]


def mark_enqueued(change_id, attendee_ids):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE venue_change_recipients
                SET enqueued_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
                WHERE change_id = %s AND attendee_id = ANY(%s)
                  AND enqueued_at IS NULL;
                """,
                (change_id, list(attendee_ids)),
            )


def record_delivery(change_id, attendee_id):
    """Simulated delivery. Returns 'delivered' or 'duplicate'.

    The delivery row and the recipient status change commit together.
    ON CONFLICT DO NOTHING on UNIQUE (change_id, attendee_id) guarantees
    at most one successful delivery record per attendee per change.
    """
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.event_id, c.version, c.new_venue, e.event_name,
                       e.venue_version
                FROM venue_changes c JOIN events e ON e.event_id = c.event_id
                WHERE c.change_id = %s;
                """,
                (change_id,),
            )
            row = cursor.fetchone()
            if row is None:
                raise ValueError(f"Unknown change {change_id}")
            event_id, version, new_venue, event_name, latest = row

            message = (
                f"[SIMULATED] '{event_name}' moved to {new_venue} "
                f"(venue change v{version}, change {change_id})"
            )

            cursor.execute(
                """
                INSERT INTO notification_deliveries
                    (change_id, attendee_id, event_id, venue_version, message)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (change_id, attendee_id) DO NOTHING
                RETURNING delivery_id;
                """,
                (change_id, attendee_id, event_id, version, message),
            )
            inserted = cursor.fetchone() is not None

            if inserted:
                cursor.execute(
                    """
                    UPDATE venue_change_recipients
                    SET status = 'delivered', attempts = attempts + 1,
                        last_error = NULL, updated_at = CURRENT_TIMESTAMP
                    WHERE change_id = %s AND attendee_id = %s;
                    """,
                    (change_id, attendee_id),
                )
                return "delivered"

            cursor.execute(
                """
                UPDATE venue_change_recipients
                SET duplicate_tasks_suppressed = duplicate_tasks_suppressed + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE change_id = %s AND attendee_id = %s;
                """,
                (change_id, attendee_id),
            )
            return "duplicate"


def record_failure(change_id, attendee_id, error, max_attempts):
    """Count a failed attempt. Returns 'failed' once attempts are exhausted."""
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE venue_change_recipients
                SET attempts = attempts + 1,
                    last_error = %s,
                    status = CASE WHEN attempts + 1 >= %s
                                  THEN 'failed' ELSE status END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE change_id = %s AND attendee_id = %s AND status <> 'delivered'
                RETURNING status;
                """,
                (str(error)[:500], max_attempts, change_id, attendee_id),
            )
            row = cursor.fetchone()
            return row[0] if row else "delivered"


def get_change_status(change_id):
    """Counts for one change, or None if the change does not exist."""
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.change_id, c.event_id, e.event_name, c.version,
                       c.previous_venue, c.new_venue, c.recipient_count,
                       c.created_at, e.venue_version
                FROM venue_changes c JOIN events e ON e.event_id = c.event_id
                WHERE c.change_id = %s;
                """,
                (change_id,),
            )
            change = cursor.fetchone()
            if change is None:
                return None

            cursor.execute(
                """
                SELECT
                    COUNT(*) FILTER (WHERE status = 'pending'),
                    COUNT(*) FILTER (WHERE status = 'delivered'),
                    COUNT(*) FILTER (WHERE status = 'failed'),
                    COUNT(*) FILTER (WHERE enqueued_at IS NULL
                                     AND status = 'pending'),
                    COALESCE(SUM(duplicate_tasks_suppressed), 0)
                FROM venue_change_recipients WHERE change_id = %s;
                """,
                (change_id,),
            )
            pending, delivered, failed, not_enqueued, dups = cursor.fetchone()

            cursor.execute(
                "SELECT COUNT(*) FROM notification_deliveries WHERE change_id = %s;",
                (change_id,),
            )
            delivery_rows = cursor.fetchone()[0]

    return {
        "change_id": str(change[0]),
        "event_id": change[1],
        "event_name": change[2],
        "version": change[3],
        "previous_venue": change[4],
        "new_venue": change[5],
        "recipient_count": change[6],
        "created_at": change[7].isoformat(sep=" ", timespec="seconds"),
        "is_latest": change[3] == change[8],
        "pending": pending,
        "delivered": delivered,
        "failed": failed,
        "pending_not_yet_in_redis": not_enqueued,
        "successful_delivery_records": delivery_rows,
        "duplicate_tasks_suppressed": int(dups),
    }


def list_changes(event_id=None):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            if event_id is None:
                cursor.execute(
                    "SELECT change_id FROM venue_changes ORDER BY created_at, version;"
                )
            else:
                cursor.execute(
                    "SELECT change_id FROM venue_changes WHERE event_id = %s "
                    "ORDER BY version;",
                    (event_id,),
                )
            ids = [str(row[0]) for row in cursor.fetchall()]
    return [get_change_status(i) for i in ids]


def get_attendee_notifications(attendee_id):
    """Delivered notifications for an attendee, flagged older/latest."""
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT d.change_id, d.event_id, d.venue_version, d.message,
                       d.delivered_at, e.venue_version
                FROM notification_deliveries d
                JOIN events e ON e.event_id = d.event_id
                WHERE d.attendee_id = %s
                ORDER BY d.delivered_at, d.venue_version;
                """,
                (attendee_id,),
            )
            return [
                {
                    "change_id": str(r[0]),
                    "event_id": r[1],
                    "venue_version": r[2],
                    "message": r[3],
                    "delivered_at": r[4].isoformat(sep=" ", timespec="seconds"),
                    "is_latest": r[2] == r[5],
                }
                for r in cursor.fetchall()
            ]
