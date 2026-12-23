"""One cursor page of posts."""

from dataclasses import dataclass

from feed.models.posts import Post
from feed.schemas.feed_position import FeedPosition
from feed.services.cursor import encode_cursor


@dataclass(frozen=True)
class PostPage:
    posts: list[Post]
    next_cursor: str | None


def cut_page(found: list[Post], limit: int) -> PostPage:
    """Cut a page from posts read with one over the limit, which tells there is a next one."""
    page = found[:limit]
    next_cursor = None
    if len(found) > limit:
        next_cursor = encode_cursor(FeedPosition.of(page[-1].created_at, page[-1].id))
    return PostPage(page, next_cursor)
