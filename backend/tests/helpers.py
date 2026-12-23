from typing import Any

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.models.base import Base
from feed.models.outbox import OutboxEvent


async def count_rows(factory: async_sessionmaker[AsyncSession], model: type[Base]) -> int:
    async with factory() as session:
        return await session.scalar(select(func.count()).select_from(model)) or 0


async def read_events(
    factory: async_sessionmaker[AsyncSession],
) -> list[tuple[str, dict[str, Any]]]:
    async with factory() as session:
        events = await session.scalars(select(OutboxEvent).order_by(OutboxEvent.id))
        return [(event.type, event.payload) for event in events]


async def publish(client: AsyncClient, category_ids: list[int]) -> int:
    response = await client.post(
        "/api/posts",
        json={"text": "Hello", "media_url": "https://a.test/1.jpg", "category_ids": category_ids},
    )
    assert response.status_code == 201, response.text
    post_id: int = response.json()["id"]
    return post_id
