import asyncio

import pytest
from conftest import World, sign_in
from helpers import count_rows, read_events
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.models.follows import AuthorFollow, CategoryFollow
from feed.models.outbox import OutboxEvent

Factory = async_sessionmaker[AsyncSession]


async def _profile(client: AsyncClient) -> tuple[int, bool]:
    body = (await client.get("/api/users/author")).json()
    return body["followers_count"], body["is_following"]


async def test_profile_shows_the_follow_state_of_the_viewer(
    client: AsyncClient, world: World
) -> None:
    guest = (await client.get("/api/users/author")).json()
    await sign_in(client, world.reader_id)
    await client.post("/api/follows", json={"target_type": "author", "target_id": world.author_id})

    assert guest == {
        "id": world.author_id,
        "handle": "author",
        "name": "Author",
        "bio": "Writes",
        "avatar_url": "https://a.test/a",
        "followers_count": 0,
        "is_following": False,
    }
    assert await _profile(client) == (1, True)
    assert (await client.get("/api/users/nobody")).status_code == 404


async def test_follow_twice_keeps_one_row_and_one_event(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.reader_id)
    body = {"target_type": "author", "target_id": world.author_id}

    first = await client.post("/api/follows", json=body)
    second = await client.post("/api/follows", json=body)

    assert (first.status_code, second.status_code) == (204, 204)
    assert await count_rows(session_factory, AuthorFollow) == 1
    assert await _profile(client) == (1, True)
    assert await read_events(session_factory) == [
        ("followed", {"follower_id": world.reader_id} | body)
    ]


async def test_unfollow_removes_the_row_and_emits_one_event(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.reader_id)
    body = {"target_type": "author", "target_id": world.author_id}
    await client.post("/api/follows", json=body)

    first = await client.delete(f"/api/follows/author/{world.author_id}")
    second = await client.delete(f"/api/follows/author/{world.author_id}")

    assert (first.status_code, second.status_code) == (204, 204)
    assert await count_rows(session_factory, AuthorFollow) == 0
    assert await _profile(client) == (0, False)
    events = await read_events(session_factory)
    assert [event_type for event_type, _ in events] == ["followed", "unfollowed"]


async def test_category_can_be_followed_and_unfollowed(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.reader_id)
    body = {"target_type": "category", "target_id": world.category_ids[0]}
    await client.post("/api/follows", json=body)
    await client.post("/api/follows", json=body)
    rows_after_follow = await count_rows(session_factory, CategoryFollow)

    await client.delete(f"/api/follows/category/{world.category_ids[0]}")

    assert rows_after_follow == 1
    assert await count_rows(session_factory, CategoryFollow) == 0
    events = await read_events(session_factory)
    assert [event_type for event_type, _ in events] == ["followed", "unfollowed"]


@pytest.mark.parametrize("target_type", ["author", "category"])
async def test_parallel_identical_follows_leave_one_row_and_one_event(
    client: AsyncClient, world: World, session_factory: Factory, target_type: str
) -> None:
    await sign_in(client, world.reader_id)
    target_id = world.author_id if target_type == "author" else world.category_ids[0]
    body = {"target_type": target_type, "target_id": target_id}
    model = AuthorFollow if target_type == "author" else CategoryFollow

    responses = await asyncio.gather(*(client.post("/api/follows", json=body) for _ in range(20)))

    assert [response.status_code for response in responses] == [204] * 20
    assert await count_rows(session_factory, model) == 1
    assert await count_rows(session_factory, OutboxEvent) == 1
    assert (await _profile(client))[0] == (1 if target_type == "author" else 0)


async def test_form_follow_redirects_back(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.reader_id)
    form = {"target_type": "author", "target_id": str(world.author_id)}

    with_referer = await client.post(
        "/api/follows", data=form, headers={"referer": "http://test/u/author"}
    )
    without_referer = await client.post("/api/follows", data=form)

    assert with_referer.status_code == 303
    assert with_referer.headers["location"] == "http://test/u/author"
    assert (without_referer.status_code, without_referer.headers["location"]) == (303, "/")
    assert await count_rows(session_factory, AuthorFollow) == 1


@pytest.mark.parametrize(
    ("content", "content_type", "status"),
    [
        (b'{"target_type": "author", "target_id": 1}', "application/json", 422),
        (b"target_type=author&target_id=1", "application/x-www-form-urlencoded", 422),
        (b'{"target_type": "planet", "target_id": 2}', "application/json", 422),
        (b"not json", "application/json", 422),
        (b"\xff\xfe", "application/x-www-form-urlencoded", 422),
        (b"\xff\xfe", "application/json", 422),
        (b"", "application/x-www-form-urlencoded", 422),
        (b'{"target_type": "author", "target_id": 999}', "application/json", 404),
        (b'{"target_type": "category", "target_id": 999}', "application/json", 404),
    ],
)
async def test_bad_follow_is_refused_and_writes_nothing(
    client: AsyncClient,
    world: World,
    session_factory: Factory,
    content: bytes,
    content_type: str,
    status: int,
) -> None:
    # The reader has id 1, so the first two cases are attempts to follow oneself
    await sign_in(client, world.reader_id)

    response = await client.post(
        "/api/follows", content=content, headers={"content-type": content_type}
    )

    assert world.reader_id == 1
    assert response.status_code == status
    assert await count_rows(session_factory, OutboxEvent) == 0
