"""Place of a post in a feed."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MICROSECOND = timedelta(microseconds=1)
MAX_PUBLISHED_AT_MICROS = (datetime.max.replace(tzinfo=UTC) - EPOCH) // MICROSECOND


@dataclass(frozen=True, order=True)
class FeedPosition:
    """Feeds are ordered by publication time, then by id."""

    published_at_micros: int
    post_id: int

    @classmethod
    def of(cls, published_at: datetime, post_id: int) -> "FeedPosition":
        return cls((published_at - EPOCH) // MICROSECOND, post_id)

    @property
    def published_at(self) -> datetime:
        return EPOCH + self.published_at_micros * MICROSECOND
