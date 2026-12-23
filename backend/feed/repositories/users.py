from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.users import User


async def get_by_id(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def get_by_handle(session: AsyncSession, handle: str) -> User | None:
    return await session.scalar(select(User).where(User.handle == handle))


async def add_followers(session: AsyncSession, user_id: int, delta: int) -> None:
    await session.execute(
        update(User).where(User.id == user_id).values(followers_count=User.followers_count + delta)
    )
