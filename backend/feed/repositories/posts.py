from datetime import datetime

from sqlalchemy import Select, exists, func, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from feed.models.follows import AuthorFollow, CategoryFollow
from feed.models.posts import Post, post_categories
from feed.models.users import User
from feed.schemas.feed_position import FeedPosition


async def get_visible(session: AsyncSession, post_id: int) -> Post | None:
    statement = (
        select(Post)
        .where(Post.id == post_id, Post.deleted_at.is_(None))
        .options(joinedload(Post.author), selectinload(Post.categories))
    )
    return await session.scalar(statement)


async def exists_visible(session: AsyncSession, post_id: int) -> bool:
    statement = select(Post.id).where(Post.id == post_id, Post.deleted_at.is_(None))
    return await session.scalar(statement) is not None


async def insert_unless_key_taken(
    session: AsyncSession, author_id: int, text: str, media_url: str, idempotency_key: str | None
) -> int | None:
    """Id of the new post; None if the author already has a post with this key."""
    statement = (
        insert(Post)
        .values(
            author_id=author_id,
            text=text,
            media_url=media_url,
            idempotency_key=idempotency_key,
        )
        .on_conflict_do_nothing(
            index_elements=[Post.author_id, Post.idempotency_key],
            index_where=Post.idempotency_key.is_not(None),
        )
        .returning(Post.id)
    )
    return await session.scalar(statement)


async def add_categories(session: AsyncSession, post_id: int, category_ids: list[int]) -> None:
    await session.execute(
        insert(post_categories).values(
            [{"post_id": post_id, "category_id": category_id} for category_id in category_ids]
        )
    )


def _with_relations() -> Select[Post]:
    return select(Post).options(joinedload(Post.author), selectinload(Post.categories))


async def get_with_relations(session: AsyncSession, post_id: int) -> Post:
    """The post even if it is deleted."""
    return (await session.scalars(_with_relations().where(Post.id == post_id))).one()


async def get_by_idempotency_key(
    session: AsyncSession, author_id: int, idempotency_key: str
) -> Post:
    """The post even if it is deleted."""
    statement = _with_relations().where(
        Post.author_id == author_id, Post.idempotency_key == idempotency_key
    )
    return (await session.scalars(statement)).one()


async def mark_deleted(session: AsyncSession, post_id: int, author_id: int) -> bool:
    """Soft-delete a live post of the author; False if there is no such post."""
    statement = (
        update(Post)
        .where(Post.id == post_id, Post.author_id == author_id, Post.deleted_at.is_(None))
        .values(deleted_at=func.now())
        .returning(Post.id)
    )
    return await session.scalar(statement) is not None


def _newest_visible(limit: int, before: FeedPosition | None) -> Select[Post]:
    statement = (
        select(Post)
        .where(Post.deleted_at.is_(None))
        .options(joinedload(Post.author), selectinload(Post.categories))
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit)
    )
    if before is None:
        return statement
    return statement.where(
        tuple_(Post.created_at, Post.id) < tuple_(before.published_at, before.post_id)
    )


async def list_latest(
    session: AsyncSession,
    limit: int,
    *,
    before: FeedPosition | None = None,
    author_id: int | None = None,
) -> list[Post]:
    """Newest live posts of all authors or of one author."""
    statement = _newest_visible(limit, before)
    if author_id is not None:
        statement = statement.where(Post.author_id == author_id)
    return list(await session.scalars(statement))


async def list_feed(
    session: AsyncSession,
    user_id: int,
    limit: int,
    *,
    before: FeedPosition | None = None,
    post_ids: list[int] | None = None,
) -> list[Post]:
    """Newest live posts of what the user follows, each once."""
    followed_author = Post.author_id.in_(
        select(AuthorFollow.author_id).where(AuthorFollow.follower_id == user_id)
    )
    followed_category = exists(
        select(post_categories.c.post_id)
        .join(CategoryFollow, CategoryFollow.category_id == post_categories.c.category_id)
        .where(post_categories.c.post_id == Post.id, CategoryFollow.follower_id == user_id)
    )
    statement = _newest_visible(limit, before).where(or_(followed_author, followed_category))
    if post_ids is not None:
        statement = statement.where(Post.id.in_(post_ids))
    return list(await session.scalars(statement))


def _latest_positions(limit: int) -> Select[datetime, int]:
    return (
        select(Post.created_at, Post.id)
        .where(Post.deleted_at.is_(None))
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit)
    )


async def _read_positions(
    session: AsyncSession, statement: Select[datetime, int]
) -> list[FeedPosition]:
    rows = await session.execute(statement)
    return [FeedPosition.of(created_at, post_id) for created_at, post_id in rows]


async def list_latest_of_author(
    session: AsyncSession, author_id: int, limit: int
) -> list[FeedPosition]:
    statement = _latest_positions(limit).where(Post.author_id == author_id)
    return await _read_positions(session, statement)


async def list_latest_of_category(
    session: AsyncSession, category_id: int, limit: int
) -> list[FeedPosition]:
    # Ordered by the copy of the post time, so the category index gives the order
    statement = (
        select(post_categories.c.post_created_at, post_categories.c.post_id)
        .join(Post, Post.id == post_categories.c.post_id)
        .where(post_categories.c.category_id == category_id, Post.deleted_at.is_(None))
        .order_by(post_categories.c.post_created_at.desc(), post_categories.c.post_id.desc())
        .limit(limit)
    )
    return await _read_positions(session, statement)


async def list_latest_of_push_followed_authors(
    session: AsyncSession, follower_id: int, limit: int
) -> list[FeedPosition]:
    """Newest posts of followed authors that are not in pull mode."""
    statement = _latest_positions(limit).where(
        Post.author_id.in_(
            select(AuthorFollow.author_id)
            .join(User, User.id == AuthorFollow.author_id)
            .where(AuthorFollow.follower_id == follower_id, User.pull_mode.is_(False))
        )
    )
    return await _read_positions(session, statement)
