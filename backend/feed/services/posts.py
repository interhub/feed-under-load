from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.outbox import EventType
from feed.models.posts import Post
from feed.models.users import User
from feed.repositories import categories, outbox, posts, users
from feed.schemas.events import PostDeletedPayload, PostPublishedPayload
from feed.services.cursor import decode_cursor
from feed.services.errors import ForbiddenError, InvalidRequestError, NotFoundError
from feed.services.post_page import PostPage, cut_page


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
    session: AsyncSession, author: User, text: str, media_url: str, category_ids: list[int]
) -> Post:
    unique_ids = set(category_ids)
    found = await categories.list_by_ids(session, unique_ids)
    if len(found) != len(unique_ids):
        raise InvalidRequestError("Unknown category")

    post = Post(author=author, text=text, media_url=media_url, categories=found, deleted_at=None)
    session.add(post)
    await session.flush()
    await session.refresh(post, attribute_names=["created_at"])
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
    return post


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
