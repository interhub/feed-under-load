import base64
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from conftest import World, sign_in
from feed_helpers import Factory, follow, read_page
from helpers import publish
from httpx import AsyncClient

from feed.models.posts import Post

FIRST_PUBLISHED_AT = datetime(2026, 1, 1, tzinfo=UTC)


async def _insert_posts(factory: Factory, world: World, count: int) -> list[int]:
    """Return ids newest first; posts share a timestamp in threes."""
    posts = [
        Post(
            author_id=world.author_id,
            text=f"Post {number}",
            media_url="https://a.test/1.jpg",
            created_at=FIRST_PUBLISHED_AT + timedelta(seconds=(count - number) // 3),
        )
        for number in range(count)
    ]
    async with factory() as session, session.begin():
        session.add_all(posts)
    newest_first = sorted(posts, key=lambda post: (post.created_at, post.id), reverse=True)
    return [post.id for post in newest_first]


async def _read_latest(client: AsyncClient, **params: str | int) -> dict[str, Any]:
    response = await client.get("/api/posts", params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def _ids(body: dict[str, Any]) -> list[int]:
    return [item["id"] for item in body["items"]]


async def test_empty_table_gives_an_empty_last_page(client: AsyncClient) -> None:
    assert await _read_latest(client) == {"items": [], "next_cursor": None}


async def test_pages_cover_all_posts_newest_first_without_repeats(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    expected = await _insert_posts(session_factory, world, 45)

    pages = [await _read_latest(client, limit=20)]
    while (cursor := pages[-1]["next_cursor"]) is not None:
        pages.append(await _read_latest(client, limit=20, cursor=cursor))

    assert [len(page["items"]) for page in pages] == [20, 20, 5]
    assert [post_id for page in pages for post_id in _ids(page)] == expected


async def test_last_full_page_has_no_next_cursor(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await _insert_posts(session_factory, world, 20)

    assert (await _read_latest(client))["next_cursor"] is None


async def test_limit_is_20_by_default_and_50_at_most(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    expected = await _insert_posts(session_factory, world, 51)

    assert _ids(await _read_latest(client)) == expected[:20]
    assert _ids(await _read_latest(client, limit=50)) == expected[:50]
    assert _ids(await _read_latest(client, limit=1)) == expected[:1]


async def test_post_published_between_reads_does_not_shift_the_next_page(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    expected = await _insert_posts(session_factory, world, 6)
    first = await _read_latest(client, limit=3)
    await sign_in(client, world.author_id)
    new_id = await publish(client, world.category_ids)

    second = await _read_latest(client, limit=3, cursor=first["next_cursor"])

    assert _ids(second) == expected[3:]
    assert _ids(await _read_latest(client, limit=1)) == [new_id]


async def test_deleted_post_is_absent(client: AsyncClient, world: World) -> None:
    await sign_in(client, world.author_id)
    kept = await publish(client, world.category_ids)
    removed = await publish(client, world.category_ids)
    assert (await client.delete(f"/api/posts/{removed}")).status_code == 204

    assert _ids(await _read_latest(client)) == [kept]


async def test_item_is_the_post_as_read_by_id(client: AsyncClient, world: World) -> None:
    await sign_in(client, world.author_id)
    post_id = await publish(client, world.category_ids)

    [item] = (await _read_latest(client))["items"]

    assert item == (await client.get(f"/api/posts/{post_id}")).json()


async def test_cursor_is_the_one_of_the_personal_feed(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    await _insert_posts(session_factory, world, 5)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)

    latest = await _read_latest(client, limit=2)

    assert latest["next_cursor"] is not None
    assert latest["next_cursor"] == (await read_page(client, limit=2))["next_cursor"]


@pytest.mark.parametrize("cookie", [None, "garbage", "signed_in"])
async def test_response_is_public_and_ignores_the_session(
    client: AsyncClient, world: World, session_factory: Factory, cookie: str | None
) -> None:
    await _insert_posts(session_factory, world, 3)
    guest = await client.get("/api/posts")
    if cookie == "signed_in":
        await sign_in(client, world.reader_id)
    elif cookie is not None:
        client.cookies.set("session", cookie)

    response = await client.get("/api/posts")

    assert response.status_code == 200
    assert response.content == guest.content
    assert response.headers["cache-control"] == "public, s-maxage=30"
    assert "set-cookie" not in response.headers
    assert "vary" not in response.headers


@pytest.mark.parametrize(
    "params",
    [
        {"cursor": ""},
        {"cursor": "abc"},
        {"cursor": base64.urlsafe_b64encode(b"1:0").decode()},
        {"cursor": "a" * 101},
        {"limit": 0},
        {"limit": 51},
        {"limit": "ten"},
    ],
)
async def test_bad_page_parameters_are_refused(
    client: AsyncClient, params: dict[str, str | int]
) -> None:
    assert (await client.get("/api/posts", params=params)).status_code == 422


async def test_author_filter_pages_only_that_authors_posts(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    expected = await _insert_posts(session_factory, world, 7)
    await sign_in(client, world.reader_id)
    await publish(client, world.category_ids)

    pages = [await _read_latest(client, author="author", limit=3)]
    while (cursor := pages[-1]["next_cursor"]) is not None:
        pages.append(await _read_latest(client, author="author", limit=3, cursor=cursor))

    assert [len(page["items"]) for page in pages] == [3, 3, 1]
    assert [post_id for page in pages for post_id in _ids(page)] == expected
    unfiltered = await _read_latest(client, limit=4)
    assert pages[0]["items"] == unfiltered["items"][1:]
    assert pages[0]["next_cursor"] == unfiltered["next_cursor"]


async def test_author_filter_hides_deleted_posts_and_ignores_handle_case(
    client: AsyncClient, world: World
) -> None:
    await sign_in(client, world.author_id)
    kept = await publish(client, world.category_ids)
    removed = await publish(client, world.category_ids)
    assert (await client.delete(f"/api/posts/{removed}")).status_code == 204

    response = await client.get("/api/posts", params={"author": "Author"})

    assert _ids(response.json()) == [kept]
    assert response.headers["cache-control"] == "public, s-maxage=30"


async def test_author_without_posts_gives_an_empty_page(client: AsyncClient, world: World) -> None:
    assert await _read_latest(client, author="reader") == {"items": [], "next_cursor": None}


async def test_unknown_author_is_not_found(client: AsyncClient, world: World) -> None:
    assert (await client.get("/api/posts", params={"author": "nobody"})).status_code == 404


@pytest.mark.parametrize("handle", ["", "no-dash", "a b", "a" * 33, "author\n"])
async def test_bad_author_handle_is_refused(client: AsyncClient, handle: str) -> None:
    assert (await client.get("/api/posts", params={"author": handle})).status_code == 422
