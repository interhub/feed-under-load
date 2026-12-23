import asyncio
import socket
import subprocess
import sys
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest

from feed.clients.circuit_breaker import CircuitBreaker, CircuitBreakerSettings, Permit
from feed.clients.comments_client import CommentsClient, CommentsClientSettings, CommentsResult

COMMENTS_DIRECTORY = Path(__file__).resolve().parents[2] / "comments"
STARTUP_DEADLINE_SECONDS = 15.0


def find_free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


@asynccontextmanager
async def raw_server(
    respond: Callable[[asyncio.StreamWriter], Awaitable[None]],
) -> AsyncIterator[str]:
    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.readuntil(b"\r\n\r\n")
        try:
            await respond(writer)
        except ConnectionError:
            pass  # the client gave up first
        finally:
            writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    async with server:
        yield f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"


class CountingTransport(httpx.AsyncBaseTransport):
    def __init__(self, inner: httpx.AsyncBaseTransport | None = None) -> None:
        self.inner = inner or httpx.AsyncHTTPTransport()
        self.request_count = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.request_count += 1
        return await self.inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self.inner.aclose()


@asynccontextmanager
async def comments_client(
    base_url: str,
    transport: httpx.AsyncBaseTransport | None = None,
    breaker: CircuitBreaker | None = None,
) -> AsyncIterator[tuple[CommentsClient, CountingTransport]]:
    counting = CountingTransport(transport)
    async with httpx.AsyncClient(base_url=base_url, transport=counting) as http_client:
        yield CommentsClient(http_client, breaker=breaker), counting


async def timed_fetch(client: CommentsClient) -> tuple[CommentsResult, float]:
    started_at = time.perf_counter()
    result = await client.fetch(7)
    elapsed_seconds = time.perf_counter() - started_at
    return result, elapsed_seconds


@pytest.fixture(scope="module")
def comments_url() -> Iterator[str]:
    """The real comments service in its own process."""
    port = find_free_port()
    url = f"http://127.0.0.1:{port}"
    command = [sys.executable, "-m", "uvicorn", "comments_app.main:app", "--port", str(port)]
    command += ["--app-dir", str(COMMENTS_DIRECTORY), "--log-level", "warning"]
    process = subprocess.Popen(command, env={})
    try:
        deadline_at = time.monotonic() + STARTUP_DEADLINE_SECONDS
        while True:
            try:
                httpx.get(f"{url}/health", timeout=0.5, trust_env=False).raise_for_status()
                break
            except httpx.TransportError:
                if process.poll() is not None or time.monotonic() > deadline_at:
                    raise
                time.sleep(0.05)
        yield url
    finally:
        process.kill()
        process.wait(timeout=5)


async def set_delay(comments_url: str, delay_ms: int) -> None:
    async with httpx.AsyncClient(base_url=comments_url, trust_env=False) as admin:
        (await admin.post("/admin/delay", json={"ms": delay_ms})).raise_for_status()


def test_default_settings_match_the_time_limits() -> None:
    settings = CommentsClientSettings()

    assert (settings.connect_timeout_seconds, settings.read_timeout_seconds) == (0.2, 0.8)
    assert (settings.write_timeout_seconds, settings.pool_timeout_seconds) == (0.2, 0.1)
    assert (settings.total_deadline_seconds, settings.retry_min_remaining_seconds) == (1.0, 0.4)
    assert settings.breaker == CircuitBreakerSettings(10.0, 10, 0.5, 5.0)


async def test_fast_answer_is_ok(comments_url: str) -> None:
    await set_delay(comments_url, 0)
    async with comments_client(comments_url) as (client, transport):
        result, elapsed_seconds = await timed_fetch(client)

    assert result.status == "ok"
    assert [comment.id for comment in result.items] == [71, 72, 73]
    assert transport.request_count == 1
    assert elapsed_seconds < 0.5


async def test_slow_answer_is_unavailable_without_retry(comments_url: str) -> None:
    await set_delay(comments_url, 3000)
    try:
        async with comments_client(comments_url) as (client, transport):
            result, elapsed_seconds = await timed_fetch(client)
    finally:
        await set_delay(comments_url, 0)

    assert result == CommentsResult(status="unavailable")
    assert transport.request_count == 1
    assert 0.75 <= elapsed_seconds < 1.05


async def test_total_deadline_stops_a_trickling_answer() -> None:
    async def trickle(writer: asyncio.StreamWriter) -> None:
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n")
        for _ in range(10):
            writer.write(b" ")
            await writer.drain()
            await asyncio.sleep(0.3)

    async with raw_server(trickle) as url, comments_client(url) as (client, _):
        result, elapsed_seconds = await timed_fetch(client)

    assert result.status == "unavailable"
    assert 0.95 <= elapsed_seconds < 1.05


async def test_refused_connection_is_retried_once() -> None:
    async with comments_client(f"http://127.0.0.1:{find_free_port()}") as (client, transport):
        result, elapsed_seconds = await timed_fetch(client)

    assert result.status == "unavailable"
    assert transport.request_count == 2
    assert elapsed_seconds < 1.05


@pytest.mark.parametrize(
    ("error_type", "failing_seconds", "expected_requests"),
    [
        (httpx.ConnectError, 0.45, 2),
        (httpx.ConnectError, 0.65, 1),
        (httpx.ConnectTimeout, 0.0, 2),
        (httpx.ReadTimeout, 0.0, 1),
        (httpx.ReadError, 0.0, 1),
    ],
)
async def test_retry_needs_a_connect_error_and_time_budget(
    error_type: type[httpx.TransportError], failing_seconds: float, expected_requests: int
) -> None:
    async def fail(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(failing_seconds)
        raise error_type("boom", request=request)

    async with comments_client("http://comments", httpx.MockTransport(fail)) as (client, sent):
        result, elapsed_seconds = await timed_fetch(client)

    assert result.status == "unavailable"
    assert sent.request_count == expected_requests
    assert elapsed_seconds < 1.05


async def test_503_is_unavailable_without_retry() -> None:
    async def refuse(writer: asyncio.StreamWriter) -> None:
        # A well-formed body: only the status makes this answer a failure.
        head = b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 13\r\n\r\n"
        writer.write(head + b'{"items": []}')

    async with raw_server(refuse) as url, comments_client(url) as (client, transport):
        result, elapsed_seconds = await timed_fetch(client)

    assert result.status == "unavailable"
    assert transport.request_count == 1
    assert elapsed_seconds < 0.5


@pytest.mark.parametrize(
    "body",
    [
        b'{"items": [',
        b"",
        b"\xff\xfe",
        b"{}",
        b'{"items": null}',
        b'{"items": [{"id": 1, "author_name": null, "text": "a", "created_at": 0}]}',
    ],
)
async def test_malformed_body_is_unavailable(body: bytes) -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=body))
    async with comments_client("http://comments", transport) as (client, _):
        result, _elapsed = await timed_fetch(client)

    assert result == CommentsResult(status="unavailable")


async def test_open_breaker_answers_at_once_without_a_network_call() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(503))
    async with comments_client("http://comments", transport) as (client, sent):
        for _ in range(10):
            await client.fetch(7)
        assert sent.request_count == 10
        result, elapsed_seconds = await timed_fetch(client)

    assert result.status == "unavailable"
    assert sent.request_count == 10
    assert elapsed_seconds < 0.01


class ManualClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def record_calls(breaker: CircuitBreaker, *, succeeded: int = 0, failed: int = 0) -> None:
    for outcome in [True] * succeeded + [False] * failed:
        permit = breaker.acquire()
        assert permit is Permit.CALL
        breaker.record(permit, succeeded=outcome)


@pytest.mark.parametrize(
    ("succeeded", "failed", "is_open"),
    [(0, 9, False), (5, 5, False), (4, 6, True), (0, 10, True)],
)
def test_breaker_needs_enough_calls_and_a_majority_of_errors(
    succeeded: int, failed: int, is_open: bool
) -> None:
    breaker = CircuitBreaker(CircuitBreakerSettings(), ManualClock())
    record_calls(breaker, succeeded=succeeded, failed=failed)

    assert (breaker.acquire() is None) is is_open


def test_breaker_forgets_calls_older_than_the_window() -> None:
    clock = ManualClock()
    breaker = CircuitBreaker(CircuitBreakerSettings(), clock)
    record_calls(breaker, failed=9)
    clock.now += 10.0
    record_calls(breaker, failed=1)

    assert breaker.acquire() is Permit.CALL


def test_breaker_lets_one_probe_after_the_pause() -> None:
    clock = ManualClock()
    breaker = CircuitBreaker(CircuitBreakerSettings(), clock)
    record_calls(breaker, failed=10)
    clock.now += 4.9
    assert breaker.acquire() is None
    clock.now += 0.1
    assert breaker.acquire() is Permit.PROBE
    assert breaker.acquire() is None

    breaker.record(Permit.PROBE, succeeded=False)
    clock.now += 4.9
    assert breaker.acquire() is None
    clock.now += 0.1
    assert breaker.acquire() is Permit.PROBE

    breaker.record(Permit.PROBE, succeeded=True)
    record_calls(breaker, failed=9)
    assert breaker.acquire() is Permit.CALL


async def test_cancelled_probe_frees_the_next_probe() -> None:
    clock = ManualClock()
    breaker = CircuitBreaker(CircuitBreakerSettings(), clock)
    record_calls(breaker, failed=10)
    clock.now += 5.0

    async def hang(_: httpx.Request) -> httpx.Response:
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    transport = httpx.MockTransport(hang)
    async with comments_client("http://comments", transport, breaker) as (client, _):
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.05):
                await client.fetch(7)

    assert breaker.acquire() is Permit.PROBE
