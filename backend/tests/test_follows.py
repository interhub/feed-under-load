import asyncio

import pytest
from conftest import World, build_client, sign_in
from fastapi import FastAPI
from feed_helpers import follow, relay_all, set_followers_count
from helpers import count_rows, read_events
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from feed.models.follows import AuthorFollow, CategoryFollow
from feed.models.outbox import OutboxEvent
from feed.models.users import User

Factory = async_sessionmaker[AsyncSession]


async def _profile(client: AsyncClient) -> tuple[int, bool]:
    body = (await client.get("/api/users/author")).json()
    return body["followers_count"], body["is_following"]


async def test_profile_shows_the_follow_state_of_the_viewer(
    app: FastAPI, client: AsyncClient, world: World
) -> None:
    guest = (await client.get("/api/users/author")).json()
    await sign_in(client, world.reader_id)
    await client.post("/api/follows", json={"target_type": "author", "target_id": world.author_id})
    await relay_all(app)

    assert guest == {
        "id": world.author_id,
        "handle": "author",
        "name": "Author",
        "bio": "Writes",
        "avatar_url": "https://a.test/a",
        "cover_url": None,
        "followers_count": 0,
        "is_following": False,
    }
    assert await _profile(client) == (1, True)
    assert (await client.get("/api/users/nobody")).status_code == 404


async def test_follow_twice_keeps_one_row_and_one_event(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.reader_id)
    body = {"target_type": "author", "target_id": world.author_id}

    first = await client.post("/api/follows", json=body)
    second = await client.post("/api/follows", json=body)
    await relay_all(app)

    assert (first.status_code, second.status_code) == (204, 204)
    assert await count_rows(session_factory, AuthorFollow) == 1
    assert await _profile(client) == (1, True)
    assert await read_events(session_factory) == [
        ("followed", {"follower_id": world.reader_id} | body)
    ]


async def test_unfollow_removes_the_row_and_emits_one_event(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.reader_id)
    body = {"target_type": "author", "target_id": world.author_id}
    await client.post("/api/follows", json=body)
    await relay_all(app)
    assert await _profile(client) == (1, True)

    first = await client.delete(f"/api/follows/author/{world.author_id}")
    second = await client.delete(f"/api/follows/author/{world.author_id}")
    await relay_all(app)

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
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory, target_type: str
) -> None:
    await sign_in(client, world.reader_id)
    target_id = world.author_id if target_type == "author" else world.category_ids[0]
    body = {"target_type": target_type, "target_id": target_id}
    model = AuthorFollow if target_type == "author" else CategoryFollow

    responses = await asyncio.gather(*(client.post("/api/follows", json=body) for _ in range(20)))
    await relay_all(app)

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


LOWERED_BIG_AUTHOR_THRESHOLD = 50


def _lower_big_author_threshold(app: FastAPI) -> None:
    app.state.settings = app.state.settings.model_copy(
        update={"big_author_threshold": LOWERED_BIG_AUTHOR_THRESHOLD}
    )


async def _signed_in_fans(app: FastAPI, factory: Factory, count: int) -> list[AsyncClient]:
    fans = [
        User(handle=f"fan{number}", name="Fan", bio="Fan", avatar_url="https://a.test/f")
        for number in range(count)
    ]
    async with factory() as session, session.begin():
        session.add_all(fans)
    readers = [build_client(app) for _ in fans]
    for reader, fan in zip(readers, fans, strict=True):
        await sign_in(reader, fan.id)
    return readers


async def _audience(factory: Factory, user_id: int) -> tuple[int, bool]:
    async with factory() as session:
        user = await session.get_one(User, user_id)
        return user.followers_count, user.pull_mode


async def _follow_event_balance(factory: Factory) -> int:
    names = [name for name, _ in await read_events(factory)]
    return names.count("followed") - names.count("unfollowed")


@pytest.mark.usefixtures("patient_limits")
async def test_hundred_parallel_follows_of_one_author_all_succeed_and_count_once(
    app: FastAPI, world: World, session_factory: Factory
) -> None:
    _lower_big_author_threshold(app)
    readers = await _signed_in_fans(app, session_factory, 100)
    body = {"target_type": "author", "target_id": world.author_id}
    repeating = readers[:20]

    responses = await asyncio.gather(
        *(reader.post("/api/follows", json=body) for reader in [*readers, *repeating])
    )
    await asyncio.gather(relay_all(app), relay_all(app))

    assert [response.status_code for response in responses] == [204] * 120
    assert await count_rows(session_factory, AuthorFollow) == 100
    assert await count_rows(session_factory, OutboxEvent) == 100
    assert await _audience(session_factory, world.author_id) == (100, True)
    for reader in readers:
        await reader.aclose()


@pytest.mark.usefixtures("patient_limits")
async def test_interleaved_follows_and_unfollows_keep_the_count_exact_and_pull_mode_on(
    app: FastAPI, world: World, session_factory: Factory
) -> None:
    _lower_big_author_threshold(app)
    readers = await _signed_in_fans(app, session_factory, 60)
    body = {"target_type": "author", "target_id": world.author_id}
    unfollow_path = f"/api/follows/author/{world.author_id}"
    await asyncio.gather(*(reader.post("/api/follows", json=body) for reader in readers))
    await relay_all(app)
    assert await _audience(session_factory, world.author_id) == (60, True)

    flipping = readers[20]
    responses = await asyncio.gather(
        *(reader.delete(unfollow_path) for reader in readers[:20]),
        *(reader.post("/api/follows", json=body) for reader in readers[30:40]),
        *(flipping.delete(unfollow_path) for _ in range(5)),
        *(flipping.post("/api/follows", json=body) for _ in range(5)),
    )
    await asyncio.gather(relay_all(app), relay_all(app))

    rows = await count_rows(session_factory, AuthorFollow)
    assert [response.status_code for response in responses] == [204] * 40
    assert rows in {39, 40}
    assert await _follow_event_balance(session_factory) == rows
    assert await _audience(session_factory, world.author_id) == (rows, True)
    for reader in readers:
        await reader.aclose()


async def test_follow_and_unfollow_answer_while_the_author_row_is_locked(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await sign_in(client, world.reader_id)
    body = {"target_type": "author", "target_id": world.author_id}

    async with session_factory() as relay, relay.begin():
        await relay.execute(
            select(User.id).where(User.id == world.author_id).with_for_update(key_share=True)
        )
        followed = await client.post("/api/follows", json=body)
        unfollowed = await client.delete(f"/api/follows/author/{world.author_id}")

    assert (followed.status_code, unfollowed.status_code) == (204, 204)
    assert await _follow_event_balance(session_factory) == 0


async def test_profile_counts_a_follow_and_an_unfollow_before_the_relay(
    client: AsyncClient, world: World
) -> None:
    await sign_in(client, world.reader_id)

    await follow(client, "author", world.author_id)
    assert await _profile(client) == (1, True)

    assert (await client.delete(f"/api/follows/author/{world.author_id}")).status_code == 204
    assert await _profile(client) == (0, False)


async def test_profile_of_a_pull_mode_author_shows_the_stored_counter(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await set_followers_count(session_factory, world.author_id, 20_000)
    await sign_in(client, world.reader_id)

    await follow(client, "author", world.author_id)

    assert await _profile(client) == (20_000, True)
