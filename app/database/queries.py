from app.database.db import get_connection


def get_event_availability():
    query = """
        SELECT
            e.event_id,
            e.event_name,
            e.campus,
            e.capacity,
            COUNT(r.reservation_id) FILTER (
                WHERE r.status = 'confirmed'
            ) AS confirmed_reservations,
            e.capacity - COUNT(r.reservation_id) FILTER (
                WHERE r.status = 'confirmed'
            ) AS available_seats,
            COALESCE(e.venue, e.campus || ' - Original Room'),
            e.venue_version
        FROM events e
        LEFT JOIN reservations r
            ON e.event_id = r.event_id
        GROUP BY e.event_id
        ORDER BY e.event_id;
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query)
            return cursor.fetchall()