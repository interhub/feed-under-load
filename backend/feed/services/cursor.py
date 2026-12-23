"""The opaque cursor of the feed."""

import base64
import binascii

from feed.schemas.common import MAX_DATABASE_ID
from feed.schemas.feed_position import MAX_PUBLISHED_AT_MICROS, FeedPosition
from feed.services.errors import InvalidRequestError

CURSOR_MAX_CHARS = 100


def encode_cursor(position: FeedPosition) -> str:
    raw = f"{position.published_at_micros}:{position.post_id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> FeedPosition:
    try:
        raw = base64.b64decode(cursor.encode("ascii"), altchars=b"-_", validate=True).decode()
        micros_text, post_id_text = raw.split(":")
        position = FeedPosition(int(micros_text), int(post_id_text))
    except (UnicodeError, binascii.Error, ValueError) as error:
        raise InvalidRequestError("Invalid cursor") from error
    if not (
        0 <= position.published_at_micros <= MAX_PUBLISHED_AT_MICROS
        and 0 < position.post_id <= MAX_DATABASE_ID
    ):
        raise InvalidRequestError("Invalid cursor")
    return position
