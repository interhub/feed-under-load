import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from comments_app.config import CommentsServiceSettings, load_settings
from comments_app.main import create_app


@asynccontextmanager
async def client_for(settings: CommentsServiceSettings) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=create_app(settings))
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def timed_get_seconds(client: AsyncClient, post_id: int = 7) -> float:
    loop = asyncio.get_running_loop()
    started_at = loop.time()
    response = await client.get("/comments", params={"post_id": post_id})
    assert response.status_code == 200
    return loop.time() - started_at


async def test_comments_are_deterministic_and_complete() -> None:
    async with client_for(CommentsServiceSettings()) as client:
        first = await client.get("/comments", params={"post_id": 7})
        second = await client.get("/comments", params={"post_id": 7})
        other = await client.get("/comments", params={"post_id": 8})

    assert first.status_code == 200
    assert first.json() == second.json()
    assert first.json() != other.json()
    items = first.json()["items"]
    assert [item["id"] for item in items] == [71, 72, 73]
    assert all(set(item) == {"id", "author_name", "text", "created_at"} for item in items)


@pytest.mark.parametrize("params", [{}, {"post_id": "abc"}, {"post_id": 0}])
async def test_bad_post_id_is_rejected(params: dict[str, str | int]) -> None:
    async with client_for(CommentsServiceSettings()) as client:
        response = await client.get("/comments", params=params)

    assert response.status_code == 422


async def test_delay_from_settings_and_changed_at_runtime() -> None:
    async with client_for(CommentsServiceSettings(delay_ms=300)) as client:
        assert (await client.get("/admin/delay")).json() == {"ms": 300}
        assert await timed_get_seconds(client) >= 0.29

        changed = await client.post("/admin/delay", json={"ms": 0})
        assert changed.json() == {"ms": 0}
        assert (await client.get("/admin/delay")).json() == {"ms": 0}
        assert await timed_get_seconds(client) < 0.1


@pytest.mark.parametrize("body", [{}, {"ms": -1}, {"ms": "slow"}, {"ms": 60_001}])
async def test_bad_delay_is_rejected_and_keeps_the_old_one(body: dict[str, str | int]) -> None:
    async with client_for(CommentsServiceSettings(delay_ms=5)) as client:
        response = await client.post("/admin/delay", json=body)
        current = await client.get("/admin/delay")

    assert response.status_code == 422
    assert current.json() == {"ms": 5}


@pytest.mark.parametrize(("fail_rate", "status_code"), [(0.0, 200), (1.0, 503)])
async def test_fail_rate_decides_the_status(fail_rate: float, status_code: int) -> None:
    async with client_for(CommentsServiceSettings(fail_rate=fail_rate)) as client:
        responses = [await client.get("/comments", params={"post_id": 1}) for _ in range(20)]

    assert {response.status_code for response in responses} == {status_code}


def test_settings_come_from_environment() -> None:
    settings = load_settings({"COMMENTS_DELAY_MS": "250", "COMMENTS_FAIL_RATE": "0.5"})

    assert settings == CommentsServiceSettings(delay_ms=250, fail_rate=0.5)
    assert load_settings({}) == CommentsServiceSettings(delay_ms=0, fail_rate=0.0)


@pytest.mark.parametrize(
    "environment",
    [
        {"COMMENTS_DELAY_MS": ""},
        {"COMMENTS_DELAY_MS": "-5"},
        {"COMMENTS_FAIL_RATE": "1.5"},
        {"COMMENTS_FAIL_RATE": "nan"},
    ],
)
def test_invalid_environment_is_an_error(environment: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        load_settings(environment)


async def test_slow_post_waits_while_another_post_answers_fast() -> None:
    settings = CommentsServiceSettings(slow_post_ids=frozenset({13}), slow_delay_ms=300)
    async with client_for(settings) as client:
        slow_seconds, fast_seconds = await asyncio.gather(
            timed_get_seconds(client, post_id=13), timed_get_seconds(client, post_id=40)
        )

    assert slow_seconds >= 0.29
    assert fast_seconds < 0.1


async def test_runtime_delay_applies_only_to_other_posts() -> None:
    settings = CommentsServiceSettings(slow_post_ids=frozenset({13}), slow_delay_ms=100)
    async with client_for(settings) as client:
        await client.post("/admin/delay", json={"ms": 400})
        slow_seconds = await timed_get_seconds(client, post_id=13)
        normal_seconds = await timed_get_seconds(client, post_id=40)

    assert 0.09 <= slow_seconds < 0.3
    assert normal_seconds >= 0.39


@pytest.mark.parametrize(
    ("raw_ids", "post_ids"),
    [("", set()), ("   ", set()), ("13", {13}), ("13, 14", {13, 14}), (" 13 ,14 ", {13, 14})],
)
def test_slow_post_ids_are_read_from_a_comma_separated_list(
    raw_ids: str, post_ids: set[int]
) -> None:
    settings = load_settings({"COMMENTS_SLOW_POST_IDS": raw_ids})

    assert settings.slow_post_ids == post_ids


def test_slow_posts_are_off_by_default() -> None:
    settings = load_settings({})

    assert settings.slow_post_ids == frozenset()
    assert settings.slow_delay_ms == 3000
    assert load_settings({"COMMENTS_SLOW_DELAY_MS": "1500"}).slow_delay_ms == 1500


@pytest.mark.parametrize(
    "environment",
    [
        {"COMMENTS_SLOW_POST_IDS": "a,13"},
        {"COMMENTS_SLOW_POST_IDS": "13,"},
        {"COMMENTS_SLOW_POST_IDS": "0"},
        {"COMMENTS_SLOW_POST_IDS": "-13"},
        {"COMMENTS_SLOW_DELAY_MS": ""},
        {"COMMENTS_SLOW_DELAY_MS": "-1"},
        {"COMMENTS_SLOW_DELAY_MS": "60001"},
    ],
)
def test_invalid_slow_settings_are_an_error(environment: dict[str, str]) -> None:
    with pytest.raises(ValidationError, match="slow_"):
        load_settings(environment)
