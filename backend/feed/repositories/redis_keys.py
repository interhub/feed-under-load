"""Names of every Redis key of the service."""

from datetime import date

EVENT_STREAM = "feed-events"
DEAD_EVENT_STREAM = "feed-events:dead"
CONSUMER_GROUP = "feed-fanout"


def user_feed(user_id: int) -> str:
    return f"feed:{user_id}"


def active_user(user_id: int) -> str:
    return f"feed:{user_id}:active"


def built_feed(user_id: int) -> str:
    return f"feed:{user_id}:built"


def feed_generation(user_id: int) -> str:
    return f"feed:{user_id}:gen"


def author_source(author_id: int) -> str:
    return f"source:author:{author_id}"


def category_source(category_id: int) -> str:
    return f"source:category:{category_id}"


def loaded_source(source_key: str) -> str:
    return f"{source_key}:loaded"


def processed_events(day: date) -> str:
    return f"processed-events:{day.isoformat()}"
