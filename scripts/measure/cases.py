"""The four measurements."""

import asyncio
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
from report import Report
from stack import (
    BASE_URL,
    HTTP_TIMEOUT_SECONDS,
    MeasureError,
    call_internal,
    comments_delay,
    open_client,
    parallel_gets,
    redis_command,
    run_browser,
)
from targets import Target, bypass_post_page, cold_post_page, fresh_comments

GUEST_REQUESTS = 100
PAGE_REQUESTS = 20
COMMENTS_DELAY_MS = 3000
CLOSED_BREAKER_SAMPLES = 5
OPEN_BREAKER_SAMPLES = 10
BREAKER_TRIP_REQUESTS = 12
# Longer than the outcome window of the circuit breaker and than its open state
BREAKER_WINDOW_SECONDS = 11.0
BREAKER_RECOVERY_SECONDS = 5.5
SCRIPT_DELAY_MS = 6000
CPU_THROTTLE_RATE = 6
CLICK_RUNS = 5
FEED_REQUESTS = 200
PUBLISH_RUNS = 10
FEED_ENTRIES = 1000
PUBLISH_CONCURRENCY = 10
FANOUT_DEADLINE_SECONDS = 180.0
POLL_PAUSE_SECONDS = 0.01
SHOWN_FAILED_IDS = 5

CLICKER_HANDLE = "anna"
READER_HANDLE = "boris"
PUBLISHER_HANDLE = "vera"
CLICK_AUTHOR_HANDLE = "duck_walks"


def _timed_get(
    client: httpx.Client, url: str, headers: dict[str, str] | None = None
) -> tuple[httpx.Response, float]:
    started_at = time.perf_counter()
    response = client.get(url, headers=headers)
    elapsed_ms = (time.perf_counter() - started_at) * 1000
    response.raise_for_status()
    return response, elapsed_ms


def _timed_target(client: httpx.Client, target: Target) -> tuple[httpx.Response, float]:
    return _timed_get(client, target.path, target.headers)


def _read_latest_post() -> dict[str, object]:
    with open_client() as client:
        response, _ = _timed_get(client, "/api/posts")
        post: dict[str, object] = response.json()["items"][0]
    return post


def _user_id(client: httpx.Client, handle: str) -> int:
    response, _ = _timed_get(client, f"/api/users/{handle}")
    return int(response.json()["id"])


@contextmanager
def _signed_in(handle: str) -> Iterator[tuple[httpx.Client, int]]:
    with open_client() as client:
        user_id = _user_id(client, handle)
        client.post("/api/session", json={"user_id": user_id}).raise_for_status()
        yield client, user_id


@contextmanager
def _follow_kept(client: httpx.Client, handle: str) -> Iterator[int]:
    """Let a measurement change the subscription and put the earlier state back."""
    profile, _ = _timed_get(client, f"/api/users/{handle}")
    author_id = int(profile.json()["id"])
    was_following = bool(profile.json()["is_following"])
    try:
        yield author_id
    finally:
        if was_following:
            body = {"target_type": "author", "target_id": author_id}
            client.post("/api/follows", json=body).raise_for_status()
        else:
            client.delete(f"/api/follows/author/{author_id}").raise_for_status()


def _count_post_renders() -> int:
    requests = call_internal("backend", "/internal/stats")["requests"]
    assert isinstance(requests, dict)
    return int(requests.get("/api/posts/{post_id}", 0))


def measure_cache(report: Report) -> None:
    url = cold_post_page(int(str(_read_latest_post()["id"]))).path
    renders_before = _count_post_renders()
    cold = parallel_gets(url, GUEST_REQUESTS)
    renders = _count_post_renders() - renders_before
    warm = parallel_gets(url, GUEST_REQUESTS)
    hits = [elapsed for status, elapsed in cold if status == "HIT"]
    report.add("cache: backend renders for 100 parallel guests", renders, "renders", len(cold))
    report.add("cache: share of HIT, cold page", 100 * len(hits) / len(cold), "%", len(cold))
    report.add_latency("cache: HIT while the page is being filled", hits)
    report.add_latency(
        "cache: HIT of a warm page", [elapsed for status, elapsed in warm if status == "HIT"]
    )
    if renders != 1:
        raise MeasureError(f"expected 1 backend render, got {renders}")


def _time_unavailable(client: httpx.Client, post_id: int, samples: int) -> list[float]:
    elapsed_samples = []
    for _ in range(samples):
        response, elapsed = _timed_target(client, fresh_comments(post_id))
        if response.json()["status"] != "unavailable":
            raise MeasureError("comments answered in spite of the delay")
        elapsed_samples.append(elapsed)
    return elapsed_samples


def measure_slow_comments(report: Report) -> None:
    post_id = int(str(_read_latest_post()["id"]))
    with open_client() as client, comments_delay(COMMENTS_DELAY_MS):
        page_samples = []
        for _ in range(PAGE_REQUESTS):
            response, elapsed = _timed_target(client, bypass_post_page(post_id))
            if response.headers.get("x-cache-status") != "BYPASS" or "<h1>" not in response.text:
                raise MeasureError("the post page was not rendered past the cache")
            page_samples.append(elapsed)
        report.add_latency("slow comments: post page HTML", page_samples)

        time.sleep(BREAKER_WINDOW_SECONDS)
        report.add_latency(
            "slow comments: API unavailable, breaker closed",
            _time_unavailable(client, post_id, CLOSED_BREAKER_SAMPLES),
        )
        time.sleep(BREAKER_WINDOW_SECONDS)
        page = bypass_post_page(post_id)
        comments = [fresh_comments(post_id).path for _ in range(CLOSED_BREAKER_SAMPLES)]
        note_samples = run_browser(
            "note",
            {
                "pagePath": page.path,
                "cookie": page.cookie,
                "commentsPaths": comments,
                "runs": CLOSED_BREAKER_SAMPLES,
            },
        )
        report.add_latency("slow comments: note visible in the browser", note_samples)
        _time_unavailable(client, post_id, BREAKER_TRIP_REQUESTS)
        report.add_latency(
            "slow comments: API unavailable, breaker open",
            _time_unavailable(client, post_id, OPEN_BREAKER_SAMPLES),
        )
    # One successful call closes the breaker, so the stack is left as it was
    time.sleep(BREAKER_RECOVERY_SECONDS)
    with open_client() as client:
        _timed_target(client, fresh_comments(post_id))


def measure_early_click(report: Report) -> None:
    with _signed_in(CLICKER_HANDLE) as (client, user_id), _follow_kept(client, CLICK_AUTHOR_HANDLE):
        samples = run_browser(
            "click",
            {
                "userId": user_id,
                "handle": CLICK_AUTHOR_HANDLE,
                "runs": CLICK_RUNS,
                "cpuRate": CPU_THROTTLE_RATE,
                "scriptDelayMs": SCRIPT_DELAY_MS,
            },
        )
    report.add_latency("early click: click to stored subscription", samples)
    # The browser scenario fails a run in which any script had arrived by then
    report.add(
        "early click: runs stored before any script arrived", len(samples), "runs", CLICK_RUNS
    )


def _post_body(category_id: object) -> dict[str, object]:
    return {
        "text": "Measurement post",
        "media_url": "https://picsum.photos/seed/measure/800/600",
        "category_ids": [category_id],
    }


def _publish(client: httpx.Client, category_id: object) -> int:
    response = client.post("/api/posts", json=_post_body(category_id))
    response.raise_for_status()
    return int(response.json()["id"])


async def _publish_many(
    cookies: httpx.Cookies, category_id: object, posts_count: int, published: list[int]
) -> None:
    slots = asyncio.Semaphore(PUBLISH_CONCURRENCY)
    async with httpx.AsyncClient(
        base_url=BASE_URL, timeout=HTTP_TIMEOUT_SECONDS, cookies=cookies
    ) as client:

        async def publish() -> None:
            async with slots:
                response = await client.post("/api/posts", json=_post_body(category_id))
                response.raise_for_status()
                published.append(int(response.json()["id"]))

        async with asyncio.TaskGroup() as tasks:
            for _ in range(posts_count):
                tasks.create_task(publish())


def _wait_for_post(reader: httpx.Client, post_id: int, deadline_seconds: float) -> None:
    deadline = time.monotonic() + deadline_seconds
    while time.monotonic() < deadline:
        response, _ = _timed_get(reader, "/api/feed?limit=1")
        items = response.json()["items"]
        if items and items[0]["id"] == post_id:
            return
        time.sleep(POLL_PAUSE_SECONDS)
    raise MeasureError(f"post {post_id} did not reach the feed in {deadline_seconds:g} s")


def measure_feed(report: Report) -> None:
    categories = _read_latest_post()["categories"]
    assert isinstance(categories, list)
    category_id = categories[0]["id"]
    published: list[int] = []
    with (
        _signed_in(READER_HANDLE) as (reader, reader_id),
        _signed_in(PUBLISHER_HANDLE) as (publisher, publisher_id),
    ):
        feed_key = f"feed:{reader_id}"
        try:
            with _follow_kept(reader, PUBLISHER_HANDLE):
                # The first read builds the feed and marks the reader active
                _timed_get(reader, "/api/feed")
                follow = {"target_type": "author", "target_id": publisher_id}
                reader.post("/api/follows", json=follow).raise_for_status()
                asyncio.run(_publish_many(publisher.cookies, category_id, FEED_ENTRIES, published))
                published.append(_publish(publisher, category_id))
                _wait_for_post(reader, published[-1], FANOUT_DEADLINE_SECONDS)
                _read_full_feed(report, reader, feed_key)
                delays = []
                for _ in range(PUBLISH_RUNS):
                    started_at = time.perf_counter()
                    published.append(_publish(publisher, category_id))
                    _wait_for_post(reader, published[-1], FANOUT_DEADLINE_SECONDS)
                    delays.append((time.perf_counter() - started_at) * 1000)
                report.add_latency("feed: publish to visible in a follower feed", delays)
        finally:
            failed_ids = _delete_posts(publisher, published)
            if failed_ids:
                shown_ids = ", ".join(str(post_id) for post_id in failed_ids[:SHOWN_FAILED_IDS])
                report.add_failure(
                    "feed: removal of measurement posts",
                    f"{len(failed_ids)} of {len(published)} deletes failed (ids {shown_ids})",
                )
            _forget_feeds(feed_key, publisher_id, category_id)


def _delete_posts(publisher: httpx.Client, post_ids: list[int]) -> list[int]:
    """Try every delete, so that one refused post leaves no others behind; return the failed."""
    failed_ids = []
    for post_id in post_ids:
        try:
            publisher.delete(f"/api/posts/{post_id}").raise_for_status()
        except httpx.HTTPError:
            failed_ids.append(post_id)
    return failed_ids


def _forget_feeds(feed_key: str, publisher_id: int, category_id: object) -> None:
    """Drop the sets the measurement filled, so the next read rebuilds them from the database.

    A thousand measurement posts push the real ones out of the capped sets of the author and
    the category, and their withdrawal leaves the sets empty while the loaded marks stay.
    """
    keys = [feed_key, f"{feed_key}:built", f"{feed_key}:active"]
    for source_key in (f"source:category:{category_id}", f"source:author:{publisher_id}"):
        keys += [source_key, f"{source_key}:loaded"]
    sys.stderr.write(
        f"dropping Redis keys {' '.join(keys)}: some may predate the run, but the measurement "
        "posts displaced their entries; they are caches rebuilt from the database\n"
    )
    redis_command("DEL", *keys)


def _read_full_feed(report: Report, reader: httpx.Client, feed_key: str) -> None:
    entries = int(redis_command("ZCARD", feed_key))
    if entries != FEED_ENTRIES:
        raise MeasureError(f"{feed_key} holds {entries} entries instead of {FEED_ENTRIES}")
    samples = []
    for _ in range(FEED_REQUESTS):
        response, elapsed = _timed_get(reader, "/api/feed")
        if not response.json()["items"]:
            raise MeasureError("the feed is empty")
        samples.append(elapsed)
    report.add_latency("feed: GET /api/feed with a full feed", samples)
    memory = int(redis_command("MEMORY", "USAGE", feed_key, "SAMPLES", "0"))
    report.add("feed: Redis memory of one feed:{id}", memory, "bytes", entries)
