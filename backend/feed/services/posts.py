from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.outbox import EventType
from feed.models.posts import Post
from feed.models.users import User
from feed.repositories import categories, outbox, posts, users
from feed.schemas.events import PostDeletedPayload, PostPublishedPayload
from feed.services.cursor import decode_cursor
from feed.services.errors import (
    ConflictError,
    ForbiddenError,
    InvalidRequestError,
    NotFoundError,
)
from feed.services.post_page import PostPage, cut_page


@dataclass(frozen=True)
class PublishResult:
    post: Post
    is_new: bool


async def get_post(session: AsyncSession, post_id: int) -> Post:
    post = await posts.get_visible(session, post_id)
    if post is None:
        raise NotFoundError("Post not found")
    return post


async def read_latest_posts(
    session: AsyncSession, cursor: str | None, limit: int, author_handle: str | None = None
) -> PostPage:
    before = None if cursor is None else decode_cursor(cursor)
    author_id = None
    if author_handle is not None:
        author = await users.get_by_handle(session, author_handle.lower())
        if author is None:
            raise NotFoundError("User not found")
        author_id = author.id
    found = await posts.list_latest(session, limit + 1, before=before, author_id=author_id)
    return cut_page(found, limit)


async def publish_post(
    session: AsyncSession,
    author: User,
    text: str,
    media_url: str,
    category_ids: list[int],
    idempotency_key: str | None,
) -> PublishResult:
    """Publish once per key of the author; a repeat returns the first post and emits no event."""
    unique_ids = set(category_ids)
    found = await categories.list_by_ids(session, unique_ids)
    if len(found) != len(unique_ids):
        raise InvalidRequestError("Unknown category")

    post_id = await posts.insert_unless_key_taken(
        session, author.id, text, media_url, idempotency_key
    )
    if post_id is None:
        assert idempotency_key is not None
        first = await posts.get_by_idempotency_key(session, author.id, idempotency_key)
        first_body = (first.text, first.media_url, {category.id for category in first.categories})
        if first_body != (text, media_url, unique_ids):
            raise ConflictError("Idempotency-Key was already used with another body")
        return PublishResult(first, is_new=False)

    await posts.add_categories(session, post_id, [category.id for category in found])
    post = await posts.get_with_relations(session, post_id)
    outbox.add_event(
        session,
        EventType.POST_PUBLISHED,
        PostPublishedPayload(
            post_id=post.id,
            author_id=author.id,
            category_ids=[category.id for category in found],
            created_at=post.created_at,
        ),
    )
    await session.commit()
    return PublishResult(post, is_new=True)


async def delete_post(session: AsyncSession, post_id: int, user_id: int) -> None:
    if not await posts.mark_deleted(session, post_id, user_id):
        # Either the post is gone or it belongs to someone else
        await get_post(session, post_id)
        raise ForbiddenError("Only the author can delete a post")

    deleted = await session.get_one(Post, post_id)
    await session.refresh(deleted, attribute_names=["categories"])
    outbox.add_event(
        session,
        EventType.POST_DELETED,
        PostDeletedPayload(
            post_id=post_id,
            author_id=user_id,
            category_ids=[category.id for category in deleted.categories],
        ),
    )
    await session.commit()
