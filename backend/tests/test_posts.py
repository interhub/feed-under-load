import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from helpers import count_rows, publish, read_events
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.models.outbox import OutboxEvent
from feed.models.posts import Post

Factory = async_sessionmaker[AsyncSession]


async def test_published_post_is_readable_and_emits_one_event(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.author_id)

    post_id = await publish(client, [*world.category_ids, world.category_ids[0]])
    body = (await client.get(f"/api/posts/{post_id}")).json()

    assert body == {
        "id": post_id,
        "text": "Hello",
        "media_url": "https://a.test/1.jpg",
        "created_at": body["created_at"],
        "author": {
            "id": world.author_id,
            "handle": "author",
            "name": "Author",
            "avatar_url": "https://a.test/a",
        },
        "categories": [
            {"id": world.category_ids[0], "slug": "nature", "title": "Nature"},
            {"id": world.category_ids[1], "slug": "food", "title": "Food"},
        ],
    }
    [(event_type, payload)] = await read_events(session_factory)
    assert event_type == "post_published"
    assert payload["post_id"] == post_id
    assert payload["category_ids"] == world.category_ids


@pytest.mark.parametrize(
    "change",
    [
        {"text": ""},
        {"text": "   "},
        {"text": "a\u0000b"},
        {"category_ids": [999]},
        {"category_ids": []},
        {"category_ids": [2**63]},
        {"media_url": "javascript:alert(1)"},
    ],
)
async def test_invalid_post_is_refused_and_writes_nothing(
    client: AsyncClient, world: World, session_factory: Factory, change: dict[str, object]
) -> None:
    await sign_in(client, world.author_id)
    body = {"text": "Hi", "media_url": "https://a.test/x", "category_ids": world.category_ids}

    response = await client.post("/api/posts", json=body | change)

    assert response.status_code == 422
    assert await count_rows(session_factory, Post) == 0
    assert await count_rows(session_factory, OutboxEvent) == 0


async def test_post_is_not_saved_when_its_event_cannot_be_written(
    app: FastAPI, world: World, session_factory: Factory
) -> None:
    async with session_factory() as session, session.begin():
        await session.execute(
            text("ALTER TABLE outbox ADD CONSTRAINT refuse_all CHECK (false) NOT VALID")
        )
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            await sign_in(client, world.author_id)
            response = await client.post(
                "/api/posts",
                json={
                    "text": "Hi",
                    "media_url": "https://a.test/x",
                    "category_ids": world.category_ids,
                },
            )
    finally:
        async with session_factory() as session, session.begin():
            await session.execute(text("ALTER TABLE outbox DROP CONSTRAINT refuse_all"))

    assert response.status_code == 500
    assert "Traceback" not in response.text
    assert await count_rows(session_factory, Post) == 0


async def test_owner_deletes_post_softly_with_one_event(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.author_id)
    post_id = await publish(client, world.category_ids)

    first = await client.delete(f"/api/posts/{post_id}")
    second = await client.delete(f"/api/posts/{post_id}")
    read = await client.get(f"/api/posts/{post_id}")

    assert (first.status_code, second.status_code, read.status_code) == (204, 404, 404)
    assert await count_rows(session_factory, Post) == 1
    events = await read_events(session_factory)
    assert [event_type for event_type, _ in events] == ["post_published", "post_deleted"]
    assert events[1][1] == {
        "post_id": post_id,
        "author_id": world.author_id,
        "category_ids": world.category_ids,
    }


async def test_deleting_someone_elses_post_is_forbidden(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.author_id)
    post_id = await publish(client, world.category_ids)
    await sign_in(client, world.reader_id)

    response = await client.delete(f"/api/posts/{post_id}")

    assert response.status_code == 403
    assert (await client.get(f"/api/posts/{post_id}")).status_code == 200
    assert await count_rows(session_factory, OutboxEvent) == 1


@pytest.mark.parametrize(
    "content",
    [
        b'{"text":"\\ud800","media_url":"https://a.test/x","category_ids":[1]}',
        b'{"text":"a","media_url":"https://a.test/x","category_ids":[NaN]}',
        b'{"text":"a","media_url":"https://a.test/\\ud800","category_ids":[1]}',
    ],
)
async def test_unserializable_input_answers_422(
    client: AsyncClient, world: World, content: bytes
) -> None:
    await sign_in(client, world.author_id)

    response = await client.post(
        "/api/posts", content=content, headers={"content-type": "application/json"}
    )

    assert response.status_code == 422
