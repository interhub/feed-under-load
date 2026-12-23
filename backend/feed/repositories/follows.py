from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.follows import AuthorFollow, CategoryFollow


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
