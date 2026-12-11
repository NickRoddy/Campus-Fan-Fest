"""Management command: inspect venue-change notification work.

  python -m app.notifier.status                 all changes
  python -m app.notifier.status --event 2       one event
  python -m app.notifier.status --change <id>   one change, with recipients
"""
import argparse

from app.database.db import get_connection
from app.database.venue_changes import get_change_status, list_changes
from app.messaging.redis_client import redis_client
from app.messaging.venue_notifications import NOTIFICATION_GROUP, NOTIFICATION_STREAM


def show(status):
    latest = "LATEST" if status["is_latest"] else "OLDER (superseded)"
    print(f"change {status['change_id']}  event {status['event_id']} "
          f"({status['event_name']})  v{status['version']}  [{latest}]")
    print(f"  {status['previous_venue']}  ->  {status['new_venue']}")
    print(f"  recipients={status['recipient_count']}  "
          f"pending={status['pending']}  delivered={status['delivered']}  "
          f"failed={status['failed']}")
    print(f"  not yet published to Redis={status['pending_not_yet_in_redis']}  "
          f"successful delivery records={status['successful_delivery_records']}  "
          f"duplicate tasks suppressed={status['duplicate_tasks_suppressed']}")


def show_recipients(change_id):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT attendee_id, status, enqueued_at IS NOT NULL, attempts,
                       duplicate_tasks_suppressed, COALESCE(last_error, '')
                FROM venue_change_recipients WHERE change_id = %s
                ORDER BY attendee_id;
                """,
                (change_id,),
            )
            print("  attendee  status     in_redis  attempts  dup_suppressed  last_error")
            for r in cursor.fetchall():
                print(f"  {r[0]:<9} {r[1]:<10} {str(r[2]):<9} {r[3]:<9} {r[4]:<15} {r[5]}")


def show_redis():
    try:
        length = redis_client.xlen(NOTIFICATION_STREAM)
        groups = redis_client.xinfo_groups(NOTIFICATION_STREAM)
        for g in groups:
            if g["name"] == NOTIFICATION_GROUP:
                print(f"redis stream '{NOTIFICATION_STREAM}': length={length} "
                      f"unacknowledged={g['pending']} lag={g.get('lag')}")
                return
        print(f"redis stream '{NOTIFICATION_STREAM}': length={length} (no consumer group yet)")
    except Exception as error:  # Redis down or stream missing
        print(f"redis: unavailable or no stream ({error.__class__.__name__})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--event", type=int)
    parser.add_argument("--change")
    args = parser.parse_args()

    if args.change:
        status = get_change_status(args.change)
        if status is None:
            print("No such change.")
        else:
            show(status)
            show_recipients(args.change)
    else:
        for status in list_changes(args.event):
            show(status)
    show_redis()
