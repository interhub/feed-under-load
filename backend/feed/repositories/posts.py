from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import (
    ColumnElement,
    Select,
    SQLColumnExpression,
    Subquery,
    exists,
    func,
    or_,
    select,
    true,
    tuple_,
    union,
    update,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, joinedload, selectinload
from sqlalchemy.sql.selectable import LateralFromClause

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


@dataclass(frozen=True)
class FeedSources:
    """Pull sources a feed read shows besides the followed authors outside pull mode."""

    pull_author_ids: list[int]
    category_ids: list[int]


def _source_authors(user_id: int, sources: FeedSources) -> Select[int]:
    return (
        select(AuthorFollow.author_id)
        .join(User, User.id == AuthorFollow.author_id)
        .where(
            AuthorFollow.follower_id == user_id,
            or_(User.pull_mode.is_(False), AuthorFollow.author_id.in_(sources.pull_author_ids)),
        )
    )


def _source_categories(user_id: int, sources: FeedSources) -> Select[int]:
    return select(CategoryFollow.category_id).where(
        CategoryFollow.follower_id == user_id,
        CategoryFollow.category_id.in_(sources.category_ids),
    )


def _older_than(
    created_at: SQLColumnExpression[datetime],
    post_id: SQLColumnExpression[int],
    before: FeedPosition | None,
) -> list[ColumnElement[bool]]:
    if before is None:
        return []
    # The plain time bound starts the index scan at the cursor; the row bound breaks ties
    return [
        created_at <= before.published_at,
        tuple_(created_at, post_id) < tuple_(before.published_at, before.post_id),
    ]


def _newest_of_each_author(
    authors: Subquery, limit: int, before: FeedPosition | None
) -> LateralFromClause:
    """Up to `limit` newest live posts of every author in `authors`, from the author index."""
    author_post = aliased(Post)
    return (
        select(author_post.id.label("post_id"), author_post.created_at.label("created_at"))
        .where(
            author_post.author_id == authors.c.author_id,
            author_post.deleted_at.is_(None),
            *_older_than(author_post.created_at, author_post.id, before),
        )
        .order_by(author_post.created_at.desc(), author_post.id.desc())
        .limit(limit)
        .lateral("author_posts")
    )


def _newest_feed_post_ids(
    user_id: int, sources: FeedSources, limit: int, before: FeedPosition | None
) -> Select[int]:
    """Ids of the newest live posts of the sources, each once, from the index of every source."""
    authors = _source_authors(user_id, sources).subquery("source_authors")
    of_author = _newest_of_each_author(authors, limit, before)
    categories = _source_categories(user_id, sources).subquery("source_categories")
    category_post = aliased(Post)
    of_category = (
        select(post_categories.c.post_id, post_categories.c.post_created_at.label("created_at"))
        .join(category_post, category_post.id == post_categories.c.post_id)
        .where(
            post_categories.c.category_id == categories.c.category_id,
            category_post.deleted_at.is_(None),
            *_older_than(post_categories.c.post_created_at, post_categories.c.post_id, before),
        )
        .order_by(post_categories.c.post_created_at.desc(), post_categories.c.post_id.desc())
        .limit(limit)
        .lateral("category_posts")
    )
    candidates = union(
        select(of_author.c.post_id, of_author.c.created_at).select_from(
            authors.join(of_author, true())
        ),
        select(of_category.c.post_id, of_category.c.created_at).select_from(
            categories.join(of_category, true())
        ),
    ).subquery("candidates")
    return (
        select(candidates.c.post_id)
        .order_by(candidates.c.created_at.desc(), candidates.c.post_id.desc())
        .limit(limit)
    )


async def list_feed(
    session: AsyncSession,
    user_id: int,
    sources: FeedSources,
    limit: int,
    *,
    before: FeedPosition | None = None,
) -> list[Post]:
    post_ids = list(await session.scalars(_newest_feed_post_ids(user_id, sources, limit, before)))
    if not post_ids:
        return []
    # Read by primary key in a second statement: joined to the id query, the planner may
    # hash the whole posts table instead of looking up a page of rows
    statement = _newest_visible(len(post_ids), None).where(Post.id.in_(post_ids))
    return list(await session.scalars(statement))


async def list_feed_posts(
    session: AsyncSession, user_id: int, sources: FeedSources, post_ids: list[int]
) -> list[Post]:
    """Live posts among `post_ids` that belong to the sources, newest first."""
    in_source_category = exists(
        select(post_categories.c.post_id).where(
            post_categories.c.post_id == Post.id,
            post_categories.c.category_id.in_(_source_categories(user_id, sources)),
        )
    )
    statement = _newest_visible(len(post_ids), None).where(
        Post.id.in_(post_ids),
        or_(Post.author_id.in_(_source_authors(user_id, sources)), in_source_category),
    )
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
    """Newest posts of followed authors that are not in pull mode, read author by author."""
    authors = (
        select(AuthorFollow.author_id)
        .join(User, User.id == AuthorFollow.author_id)
        .where(AuthorFollow.follower_id == follower_id, User.pull_mode.is_(False))
        .subquery("push_authors")
    )
    of_author = _newest_of_each_author(authors, limit, None)
    statement = (
        select(of_author.c.created_at, of_author.c.post_id)
        .select_from(authors.join(of_author, true()))
        .order_by(of_author.c.created_at.desc(), of_author.c.post_id.desc())
        .limit(limit)
    )
    return await _read_positions(session, statement)
