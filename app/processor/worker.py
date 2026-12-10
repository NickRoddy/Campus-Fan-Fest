import json
import time

from redis.exceptions import RedisError, ResponseError

from app.messaging.redis_client import redis_client
from app.database.reservations import (
    create_reservation,
    update_reservation_request
)


RESERVATION_STREAM = "reservations"
CONSUMER_GROUP = "reservation_processors"
CONSUMER_NAME = "processor_1"


def create_consumer_group():
    try:
        redis_client.xgroup_create(
            name=RESERVATION_STREAM,
            groupname=CONSUMER_GROUP,
            id="0",
            mkstream=True
        )
        print("Consumer group created.")

    except ResponseError as error:
        if "BUSYGROUP" in str(error):
            print("Consumer group already exists.")
        else:
            raise



def process_reservation(message_id, message_data):
    try:
        message = json.loads(message_data["payload"])

        result = create_reservation(
            attendee_id=int(message["attendee_id"]),
            event_id=int(message["event_id"]),
            idempotency_key=message["idempotency_key"]
        )

        if isinstance(result, int):
            status = "confirmed"
        else:
            status = result

        update_reservation_request(
            request_id=message["request_id"],
            status=status
        )

        print(
            f"Processed request {message['request_id']}: {result}"
        )

        redis_client.xack(
            RESERVATION_STREAM,
            CONSUMER_GROUP,
            message_id
        )

    except Exception as error:
        print(f"Error processing message {message_id}: {error}")



def start_worker():
    print("Waiting for reservation requests...")

    while True:
        try:
            # First, check for previously delivered but
            # unacknowledged messages assigned to this consumer.
            messages = redis_client.xreadgroup(
                groupname=CONSUMER_GROUP,
                consumername=CONSUMER_NAME,
                streams={RESERVATION_STREAM: "0"},
                count=1,
                block=1000
            )

            # If there are no pending messages, get new messages.
            if not messages:
                messages = redis_client.xreadgroup(
                    groupname=CONSUMER_GROUP,
                    consumername=CONSUMER_NAME,
                    streams={RESERVATION_STREAM: ">"},
                    count=1,
                    block=5000
                )

            for stream_name, stream_messages in messages:
                for message_id, message_data in stream_messages:
                    process_reservation(message_id, message_data)

        except RedisError as error:
            print(f"Redis connection error: {error}")
            time.sleep(3)

if __name__ == "__main__":
    create_consumer_group()
    print("Reservation processor is ready.")
    start_worker()