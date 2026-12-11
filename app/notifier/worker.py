"""Separate notification process.

Run:  python -m app.notifier.worker

Reads venue-change tasks from a Redis Stream consumer group and writes
SIMULATED deliveries to PostgreSQL. It runs independently from the API and
the reservation processor.

Acknowledgement rule: a task is XACKed only AFTER its delivery record is
committed in PostgreSQL (or it is permanently failed). If the process stops
in between, Redis still lists the task as pending and it is retried.
"""
import json
import os
import time

from redis.exceptions import RedisError, ResponseError

from app.database.venue_changes import record_delivery, record_failure
from app.messaging.redis_client import redis_client
from app.messaging.venue_notifications import (
    NOTIFICATION_GROUP,
    NOTIFICATION_STREAM,
    republish_unenqueued,
)

CONSUMER_NAME = os.getenv("NOTIFIER_NAME", "notifier_1")
MAX_ATTEMPTS = int(os.getenv("NOTIFIER_MAX_ATTEMPTS", "3"))
SWEEP_EVERY_SECONDS = 10
SWEEP_MIN_AGE_SECONDS = 5          # grace so we do not race the API's own publish
CLAIM_IDLE_MS = 30000              # take over tasks left by a dead consumer

# --- Test hooks used by the experiments (off by default) -----------------
# Crash (os._exit) right after the Nth delivery record is committed and
# BEFORE the XACK. Used for experiment N05.
CRASH_AFTER_DELIVERY = int(os.getenv("NOTIFIER_CRASH_AFTER_DELIVERY", "0"))
# Comma separated attendee ids whose simulated delivery always fails.
FAIL_ATTENDEES = {
    int(x) for x in os.getenv("NOTIFIER_FAIL_ATTENDEES", "").split(",") if x.strip()
}
# Seconds to pause per task so a stop/crash can be staged.
TASK_DELAY = float(os.getenv("NOTIFIER_TASK_DELAY", "0"))

recorded_in_this_process = 0


def log(text):
    print(f"{time.strftime('%H:%M:%S')} [{CONSUMER_NAME}] {text}", flush=True)


def create_consumer_group():
    try:
        redis_client.xgroup_create(
            NOTIFICATION_STREAM, NOTIFICATION_GROUP, id="0", mkstream=True
        )
        log("consumer group created")
    except ResponseError as error:
        if "BUSYGROUP" not in str(error):
            raise


def process(message_id, data):
    global recorded_in_this_process
    task = json.loads(data["payload"])
    change_id = task["change_id"]
    attendee_id = int(task["attendee_id"])
    label = f"change={change_id} v{task['version']} attendee={attendee_id}"

    try:
        if attendee_id in FAIL_ATTENDEES:
            raise RuntimeError("simulated delivery failure")

        outcome = record_delivery(change_id, attendee_id)
        log(f"{outcome.upper()} {label} (stream id {message_id})")

        recorded_in_this_process += 1
        if CRASH_AFTER_DELIVERY and recorded_in_this_process >= CRASH_AFTER_DELIVERY:
            log("SIMULATED CRASH after delivery record, before XACK")
            os._exit(1)

    except RuntimeError as error:
        state = record_failure(change_id, attendee_id, error, MAX_ATTEMPTS)
        log(f"ERROR {label}: {error} -> recipient status {state}")
        if state != "failed":
            return          # leave un-acked; it will be retried
    # Delivered, duplicate, or permanently failed: acknowledge.
    redis_client.xack(NOTIFICATION_STREAM, NOTIFICATION_GROUP, message_id)


def read(stream_id, block):
    return redis_client.xreadgroup(
        NOTIFICATION_GROUP, CONSUMER_NAME,
        {NOTIFICATION_STREAM: stream_id}, count=10, block=block,
    )


def claim_stale():
    try:
        claimed = redis_client.xautoclaim(
            NOTIFICATION_STREAM, NOTIFICATION_GROUP, CONSUMER_NAME,
            min_idle_time=CLAIM_IDLE_MS, start_id="0-0", count=10,
        )
        return claimed[1]
    except ResponseError:
        return []


def recover():
    """Run at startup: republish work that never reached Redis."""
    count = republish_unenqueued(min_age_seconds=0)
    log(f"startup recovery: republished {count} task(s) that were recorded "
        f"in PostgreSQL but never published to Redis")


def run():
    create_consumer_group()
    recover()
    last_sweep = time.time()
    log("notification worker ready")

    while True:
        try:
            # 1) tasks delivered to this consumer but never acknowledged
            messages = read("0", block=None)
            entries = [e for _, es in messages for e in es]
            # 2) tasks stuck with a dead consumer
            if not entries:
                entries = claim_stale()
            # 3) new tasks
            if not entries:
                messages = read(">", block=2000)
                entries = [e for _, es in messages for e in es]

            for message_id, data in entries:
                process(message_id, data)
                if TASK_DELAY:
                    time.sleep(TASK_DELAY)

            if time.time() - last_sweep > SWEEP_EVERY_SECONDS:
                n = republish_unenqueued(SWEEP_MIN_AGE_SECONDS)
                if n:
                    log(f"periodic sweep republished {n} task(s)")
                last_sweep = time.time()

        except RedisError as error:
            log(f"Redis error: {error}")
            time.sleep(3)


if __name__ == "__main__":
    run()
