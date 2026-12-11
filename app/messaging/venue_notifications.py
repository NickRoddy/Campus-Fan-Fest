"""Publishing venue-change notification work to Redis.

One stream message per (venue change, attendee). The message is only a
pointer to work that is already recorded in PostgreSQL.
"""
import json

import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.database.venue_changes import get_unenqueued_tasks, mark_enqueued
from app.messaging.redis_client import redis_client

NOTIFICATION_STREAM = "venue_notifications"
NOTIFICATION_GROUP = "venue_notifiers"

# The API publishes with short timeouts so an unreachable or hung Redis
# (for example a stopped container whose port still accepts connections)
# cannot block the organizer's request. The shared client has no read timeout.
_conn = redis_client.connection_pool.connection_kwargs
publish_client = redis.Redis(
    host=_conn.get("host", "localhost"),
    port=_conn.get("port", 6379),
    db=_conn.get("db", 0),
    username=_conn.get("username"),
    password=_conn.get("password"),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
    retry=Retry(NoBackoff(), 0),   # fail fast; recovery sweep handles it
)


def publish_tasks(tasks):
    """XADD each task, then record enqueued_at. Returns number published.

    If we crash between XADD and mark_enqueued, the task is published again
    by the recovery sweep. That is safe: delivery is idempotent.
    """
    by_change = {}
    for task in tasks:
        publish_client.xadd(
            NOTIFICATION_STREAM, {"payload": json.dumps(task)}
        )
        by_change.setdefault(task["change_id"], []).append(task["attendee_id"])

    for change_id, attendee_ids in by_change.items():
        mark_enqueued(change_id, attendee_ids)

    return len(tasks)


def publish_change(change_id):
    return publish_tasks(get_unenqueued_tasks(change_id=change_id))


def republish_unenqueued(min_age_seconds=0):
    """Recovery sweep: publish pending work that never reached Redis."""
    return publish_tasks(get_unenqueued_tasks(min_age_seconds=min_age_seconds))
