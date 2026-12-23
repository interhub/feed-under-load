from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.users import User


async def get_by_id(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def get_by_handle(session: AsyncSession, handle: str) -> User | None:
    return await session.scalar(select(User).where(User.handle == handle))


async def add_followers(
    session: AsyncSession, user_id: int, delta: int, big_author_threshold: int
) -> None:
    """Change the audience; pull mode turns on in the same statement and never turns off."""
    followers_count = User.followers_count + delta
    await session.execute(
        update(User)
        .where(User.id == user_id)
        .values(
            followers_count=followers_count,
            pull_mode=or_(User.pull_mode, followers_count > big_author_threshold),
        )
    )
