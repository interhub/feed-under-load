"""Paging the feed past the oldest entry of a set cut at its size limit."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from conftest import World, sign_in
from fastapi import FastAPI
from feed_helpers import (
    Factory,
    add_user,
    drain,
    feed_ids,
    follow,
    insert_posts,
    personal_ids,
    read_page,
    set_followers_count,
)
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import func, update
from test_database_down import closed_port

from feed.api.pagination import MAX_PAGE_SIZE
from feed.cache import REQUEST_SOCKET_TIMEOUT_SECONDS, create_redis
from feed.models.posts import Post
from feed.repositories import feed_cache, redis_keys
from feed.repositories.feed_cache import CachedSet, SetWindow
from feed.schemas.feed_position import FeedPosition
from feed.services.cursor import encode_cursor

BASE_TIME = datetime(2026, 1, 1, tzinfo=UTC)
PULL_POSTS_COUNT = 1500
PUSH_POSTS_COUNT = 300
CATEGORY_POSTS_COUNT = 50
PAGE_SIZE = 20
PAGES_BEFORE_FLUSH = 10
BIG_AUDIENCE_FOLLOWERS = 20_000
OLD_AUTHOR_POSTS_COUNT = feed_cache.FEED_MAX_ENTRIES
NEW_AUTHOR_POSTS_COUNT = 300
# More hidden entries at the top than a full page leaves room for in one Redis round
HIDDEN_TOP_ENTRIES_COUNT = 60


@dataclass(frozen=True)
class CutSetFeed:
    """A reader of a pull author with more posts than a set keeps, a push author and a category."""

    expected_ids: list[int]
    deleted_ids: list[int]
    floor: FeedPosition


def _minutes_ago(minutes: float) -> datetime:
    return BASE_TIME - timedelta(minutes=minutes)


async def _mark_deleted(factory: Factory, post_ids: list[int]) -> None:
    async with factory() as session, session.begin():
        await session.execute(
            update(Post).where(Post.id.in_(post_ids)).values(deleted_at=func.now())
        )


async def _cut_set_feed(client: AsyncClient, world: World, factory: Factory) -> CutSetFeed:
    await set_followers_count(factory, world.author_id, BIG_AUDIENCE_FOLLOWERS)
    push_author_id = await add_user(factory, "pusher")
    category_author_id = await add_user(factory, "unfollowed")
    pull_times = [_minutes_ago(number) for number in range(PULL_POSTS_COUNT)]
    push_times = [_minutes_ago(number * 5 + 0.5) for number in range(PUSH_POSTS_COUNT)]
    category_times = [_minutes_ago(number * 30 + 0.2) for number in range(CATEGORY_POSTS_COUNT)]
    pull_ids = await insert_posts(factory, world.author_id, pull_times)
    push_ids = await insert_posts(factory, push_author_id, push_times)
    category_ids = await insert_posts(
        factory, category_author_id, category_times, category_id=world.category_ids[0]
    )
    # Every deleted post is older than the oldest entry the pull set keeps
    deleted_ids = [pull_ids[1200], push_ids[250], category_ids[45]]
    await _mark_deleted(factory, deleted_ids)
    positions = {
        post_id: FeedPosition.of(published_at, post_id)
        for post_id, published_at in [
            *zip(pull_ids, pull_times, strict=True),
            *zip(push_ids, push_times, strict=True),
            *zip(category_ids, category_times, strict=True),
        ]
    }
    live_ids = [post_id for post_id in positions if post_id not in deleted_ids]
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await follow(client, "author", push_author_id)
    await follow(client, "category", world.category_ids[0])
    return CutSetFeed(
        expected_ids=sorted(live_ids, key=positions.__getitem__, reverse=True),
        deleted_ids=deleted_ids,
        floor=positions[pull_ids[feed_cache.FEED_MAX_ENTRIES - 1]],
    )


async def _walk_flushing_redis(app: FastAPI, client: AsyncClient) -> list[int]:
    body = await read_page(client, limit=PAGE_SIZE)
    ids = [item["id"] for item in body["items"]]
    pages_read = 1
    while body["next_cursor"] is not None:
        if pages_read == PAGES_BEFORE_FLUSH:
            await app.state.redis.flushdb()
        body = await read_page(client, limit=PAGE_SIZE, cursor=body["next_cursor"])
        ids += [item["id"] for item in body["items"]]
        pages_read += 1
    return ids


async def test_paging_past_a_cut_pull_set_returns_every_post_once_in_order(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    feed = await _cut_set_feed(client, world, session_factory)

    ids = await feed_ids(client, limit=PAGE_SIZE)

    assert len(ids) == PULL_POSTS_COUNT + PUSH_POSTS_COUNT + CATEGORY_POSTS_COUNT - 3
    assert ids == feed.expected_ids


async def test_deleted_posts_below_the_floor_are_absent(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    feed = await _cut_set_feed(client, world, session_factory)

    ids = await feed_ids(client, limit=PAGE_SIZE)

    assert set(ids).isdisjoint(feed.deleted_ids)
    assert ids == feed.expected_ids


async def test_cursor_at_the_floor_gives_the_next_older_post(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    feed = await _cut_set_feed(client, world, session_factory)
    await read_page(client, limit=PAGE_SIZE)
    floor_index = feed.expected_ids.index(feed.floor.post_id)

    body = await read_page(client, limit=2, cursor=encode_cursor(feed.floor))

    assert [item["id"] for item in body["items"]] == feed.expected_ids[
        floor_index + 1 : floor_index + 3
    ]


async def test_redis_emptied_while_paging_gives_the_same_sequence(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    feed = await _cut_set_feed(client, world, session_factory)

    ids = await _walk_flushing_redis(app, client)

    assert ids == feed.expected_ids


async def test_database_path_gives_the_same_sequence(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    feed = await _cut_set_feed(client, world, session_factory)
    healthy_redis = app.state.redis
    app.state.redis = create_redis(
        f"redis://127.0.0.1:{closed_port()}/0", REQUEST_SOCKET_TIMEOUT_SECONDS
    )
    try:
        ids = await feed_ids(client, limit=PAGE_SIZE)
    finally:
        await app.state.redis.aclose()
        app.state.redis = healthy_redis

    assert ids == feed.expected_ids


async def test_active_reader_following_an_author_pages_through_all_their_posts(
    app: FastAPI, client: AsyncClient, world: World, session_factory: Factory
) -> None:
    old_times = [
        _minutes_ago(NEW_AUTHOR_POSTS_COUNT + number) for number in range(OLD_AUTHOR_POSTS_COUNT)
    ]
    old_ids = await insert_posts(session_factory, world.author_id, old_times)
    new_author_id = await add_user(session_factory, "newcomer")
    new_times = [_minutes_ago(number) for number in range(NEW_AUTHOR_POSTS_COUNT)]
    new_ids = await insert_posts(session_factory, new_author_id, new_times)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await drain(app)
    await read_page(client, limit=PAGE_SIZE)
    assert len(await personal_ids(app, world)) == OLD_AUTHOR_POSTS_COUNT

    await follow(client, "author", new_author_id)
    await drain(app)
    ids = await feed_ids(client, limit=PAGE_SIZE)

    assert ids == new_ids + old_ids


async def _push_feed_with_hidden_top(
    client: AsyncClient, world: World, factory: Factory
) -> list[int]:
    """A built personal feed whose newest entries are posts deleted after it was built."""
    push_times = [_minutes_ago(number + 1) for number in range(PUSH_POSTS_COUNT)]
    push_ids = await insert_posts(factory, world.author_id, push_times)
    await sign_in(client, world.reader_id)
    await follow(client, "author", world.author_id)
    await read_page(client)
    await _mark_deleted(factory, push_ids[:HIDDEN_TOP_ENTRIES_COUNT])
    return push_ids[HIDDEN_TOP_ENTRIES_COUNT:]


async def test_hidden_entries_at_the_top_still_give_a_full_page_in_order(
    client: AsyncClient, world: World, session_factory: Factory
) -> None:
    live_ids = await _push_feed_with_hidden_top(client, world, session_factory)

    body = await read_page(client, limit=MAX_PAGE_SIZE)

    assert [item["id"] for item in body["items"]] == live_ids[:MAX_PAGE_SIZE]
    assert body["next_cursor"] is not None


async def test_floor_raised_between_rounds_gives_every_post_once_in_order(
    monkeypatch: pytest.MonkeyPatch,
    app: FastAPI,
    client: AsyncClient,
    world: World,
    session_factory: Factory,
) -> None:
    newest_author_id = await add_user(session_factory, "newest")
    await set_followers_count(session_factory, newest_author_id, BIG_AUDIENCE_FOLLOWERS)
    newest_ids = await insert_posts(session_factory, newest_author_id, [_minutes_ago(0)])
    await sign_in(client, world.reader_id)
    await follow(client, "author", newest_author_id)
    live_ids = await _push_feed_with_hidden_top(client, world, session_factory)
    mark_key = redis_keys.loaded_source(redis_keys.author_source(newest_author_id))
    real_read_windows = feed_cache.read_windows
    rounds: list[FeedPosition | None] = []

    async def read_with_mark_lost_before_second_round(
        redis: Redis, cached_sets: Sequence[CachedSet], before: FeedPosition | None, count: int
    ) -> list[SetWindow]:
        rounds.append(before)
        if len(rounds) == 2:
            await redis.delete(mark_key)
        return await real_read_windows(redis, cached_sets, before, count)

    monkeypatch.setattr(feed_cache, "read_windows", read_with_mark_lost_before_second_round)

    ids = await feed_ids(client, limit=MAX_PAGE_SIZE)

    assert rounds[0] is None
    assert rounds[1] is not None
    assert ids == newest_ids + live_ids
