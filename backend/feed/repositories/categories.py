from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from feed.models.posts import Category


async def get_by_id(session: AsyncSession, category_id: int) -> Category | None:
    return await session.get(Category, category_id)


async def list_by_ids(session: AsyncSession, category_ids: set[int]) -> list[Category]:
    statement = select(Category).where(Category.id.in_(category_ids)).order_by(Category.id)
    return list(await session.scalars(statement))
