from dataclasses import dataclass

from sqlalchemy import delete, literal, select, union_all
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.follows import AuthorFollow, CategoryFollow
from feed.models.users import User
from feed.schemas.follows import TargetType


async def insert_author_follow(session: AsyncSession, follower_id: int, author_id: int) -> bool:
    statement = (
        insert(AuthorFollow)
        .values(follower_id=follower_id, author_id=author_id)
        .on_conflict_do_nothing()
        .returning(AuthorFollow.author_id)
    )
    return await session.scalar(statement) is not None


async def insert_category_follow(session: AsyncSession, follower_id: int, category_id: int) -> bool:
    statement = (
        insert(CategoryFollow)
        .values(follower_id=follower_id, category_id=category_id)
        .on_conflict_do_nothing()
        .returning(CategoryFollow.category_id)
    )
    return await session.scalar(statement) is not None


async def delete_author_follow(session: AsyncSession, follower_id: int, author_id: int) -> bool:
    statement = (
        delete(AuthorFollow)
        .where(AuthorFollow.follower_id == follower_id, AuthorFollow.author_id == author_id)
        .returning(AuthorFollow.author_id)
    )
    return await session.scalar(statement) is not None


async def delete_category_follow(session: AsyncSession, follower_id: int, category_id: int) -> bool:
    statement = (
        delete(CategoryFollow)
        .where(
            CategoryFollow.follower_id == follower_id,
            CategoryFollow.category_id == category_id,
        )
        .returning(CategoryFollow.category_id)
    )
    return await session.scalar(statement) is not None


async def is_following_author(session: AsyncSession, follower_id: int, author_id: int) -> bool:
    statement = select(AuthorFollow.author_id).where(
        AuthorFollow.follower_id == follower_id, AuthorFollow.author_id == author_id
    )
    return await session.scalar(statement) is not None


async def list_follower_ids(
    session: AsyncSession, author_id: int, after_id: int, limit: int
) -> list[int]:
    statement = (
        select(AuthorFollow.follower_id)
        .where(AuthorFollow.author_id == author_id, AuthorFollow.follower_id > after_id)
        .order_by(AuthorFollow.follower_id)
        .limit(limit)
    )
    return list(await session.scalars(statement))


@dataclass(frozen=True)
class PullSource:
    """A followed source whose posts are read from its shared set, not copied to the feed."""

    target_type: TargetType
    target_id: int


async def list_pull_sources(
    session: AsyncSession, follower_id: int, limit: int
) -> list[PullSource]:
    """Followed authors in pull mode and followed categories, most recently followed first."""
    authors = (
        select(
            literal(TargetType.AUTHOR.value).label("target_type"),
            AuthorFollow.author_id.label("target_id"),
            AuthorFollow.created_at.label("followed_at"),
        )
        .join(User, User.id == AuthorFollow.author_id)
        .where(AuthorFollow.follower_id == follower_id, User.pull_mode.is_(True))
    )
    categories = select(
        literal(TargetType.CATEGORY.value).label("target_type"),
        CategoryFollow.category_id.label("target_id"),
        CategoryFollow.created_at.label("followed_at"),
    ).where(CategoryFollow.follower_id == follower_id)
    sources = union_all(authors, categories).subquery()
    statement = (
        select(sources.c.target_type, sources.c.target_id)
        .order_by(sources.c.followed_at.desc(), sources.c.target_type, sources.c.target_id.desc())
        .limit(limit)
    )
    rows = await session.execute(statement)
    return [PullSource(TargetType(target_type), target_id) for target_type, target_id in rows]
