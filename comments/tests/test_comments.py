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


async def timed_get_seconds(client: AsyncClient) -> float:
    loop = asyncio.get_running_loop()
    started_at = loop.time()
    response = await client.get("/comments", params={"post_id": 7})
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
