"""Access to the running compose stack: published address, containers, internal routes."""

import json
import os
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = os.environ.get("BASE_URL", "http://localhost:8080")
COMMAND_TIMEOUT_SECONDS = 60
HTTP_TIMEOUT_SECONDS = 30.0
SERVICES = frozenset({"postgres", "redis", "backend", "worker", "comments", "frontend", "nginx"})

# Runs inside a container: internal routes are not exposed by nginx
CALL_INTERNAL = (
    "import sys,urllib.request as u;"
    "body=sys.argv[2].encode() if len(sys.argv)>2 else None;"
    "request=u.Request(sys.argv[1],body,{'content-type':'application/json'});"
    "print(u.urlopen(request,timeout=10).read().decode())"
)
BACKEND_COMMENTS_URL = "http://127.0.0.1:8000/api/posts/{post_id}/comments"
COMMENTS_READY_LINE = "ready"
# Comments calls that must reach the backend go around nginx: a cached "unavailable" answer
# outlives its 2 s lifetime as a STALE copy served while nginx refreshes it, so waiting between
# calls through nginx would still time the cache. The script runs inside the backend container,
# says "ready" once started, then answers each post id read from stdin with one JSON line
CALL_COMMENTS = (
    "import json,sys,time,urllib.request as u\n"
    f"print({COMMENTS_READY_LINE!r},flush=True)\n"
    "for line in iter(sys.stdin.readline,''):\n"
    " started=time.perf_counter()\n"
    " try: body=u.urlopen(sys.argv[1].format(post_id=int(line)),timeout=10).read()\n"
    # 503 with {"status":"unavailable"} is one of the answers being measured
    " except u.HTTPError as error: body=error.read()\n"
    " elapsed_ms=(time.perf_counter()-started)*1000\n"
    " print(json.dumps({'elapsed_ms':elapsed_ms,'body':json.loads(body)}),flush=True)"
)
BACKEND_COMMENTS_ARGS = (
    "exec",
    "-T",
    "backend",
    "python",
    "-c",
    CALL_COMMENTS,
    BACKEND_COMMENTS_URL,
)


class MeasureError(Exception):
    """A measurement could not be taken or its result is wrong."""


def compose(*args: str, input_text: str | None = None) -> str:
    result = subprocess.run(
        ["docker", "compose", *args],
        cwd=ROOT,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=COMMAND_TIMEOUT_SECONDS,
        check=False,
    )
    if result.returncode != 0:
        lines = result.stderr.strip().splitlines()
        reason = lines[-1] if lines else f"exit code {result.returncode}"
        raise MeasureError(f"docker compose {args[0]} failed: {reason}")
    return result.stdout.strip()


def check_running() -> None:
    running = set(compose("ps", "--status", "running", "--services").split())
    missing = sorted(SERVICES - running)
    if missing:
        raise MeasureError(f"the stack is not running (no {', '.join(missing)})")
    with open_client() as client:
        client.get("/").raise_for_status()


def open_client() -> httpx.Client:
    return httpx.Client(base_url=BASE_URL, timeout=HTTP_TIMEOUT_SECONDS)


def parallel_gets(path: str, requests_count: int) -> list[tuple[str, float]]:
    """GET one address at once; return the cache status and the milliseconds of each.

    curl, because an async Python client adds hundreds of milliseconds of its own queueing.
    """
    command = ["curl", "--silent", "--show-error", "--fail", "--noproxy", "*", "--parallel"]
    command += ["--parallel-immediate", "--parallel-max", str(requests_count)]
    command += ["--max-time", f"{HTTP_TIMEOUT_SECONDS:g}"]
    command += ["--write-out", "%{http_code} %{time_total} %header{x-cache-status}\\n"]
    command += ["--output", "/dev/null", f"{BASE_URL}{path}"] * requests_count
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=COMMAND_TIMEOUT_SECONDS, check=False
    )
    rows = [line.split() for line in result.stdout.splitlines()]
    answered = [(row[2], float(row[1]) * 1000) for row in rows if len(row) == 3 and row[0] == "200"]
    if result.returncode != 0 or len(answered) != requests_count:
        lines = result.stderr.strip().splitlines()
        reason = lines[0] if lines else f"exit code {result.returncode}"
        raise MeasureError(f"{len(answered)} of {requests_count} requests answered: {reason}")
    return answered


def call_internal(service: str, path: str, body: object = None) -> dict[str, object]:
    arguments = [f"http://127.0.0.1:8000{path}"]
    if body is not None:
        arguments.append(json.dumps(body))
    answer = compose("exec", "-T", service, "python", "-c", CALL_INTERNAL, *arguments)
    parsed: dict[str, object] = json.loads(answer)
    return parsed


def backend_comments(post_id: int, calls: int) -> list[tuple[str, float]]:
    """Call the comments of a post on the backend one after another, past the nginx cache.

    Returns the status of each answer and its milliseconds, timed inside the container.
    """
    lines = compose(*BACKEND_COMMENTS_ARGS, input_text=f"{post_id}\n" * calls).splitlines()
    if not lines or lines[0] != COMMENTS_READY_LINE or len(lines) != calls + 1:
        raise MeasureError(f"{max(len(lines) - 1, 0)} of {calls} backend comments calls answered")
    answers: list[dict[str, Any]] = [json.loads(line) for line in lines[1:]]
    return [(str(answer["body"]["status"]), float(answer["elapsed_ms"])) for answer in answers]


def redis_command(*args: str) -> str:
    return compose("exec", "-T", "redis", "redis-cli", *args)


@contextmanager
def comments_delay(milliseconds: int) -> Iterator[None]:
    try:
        call_internal("comments", "/admin/delay", {"ms": milliseconds})
        yield
    finally:
        call_internal("comments", "/admin/delay", {"ms": 0})


def run_browser(scenario: str, parameters: dict[str, object]) -> list[float]:
    script = Path(__file__).with_name("browser.mjs")
    result = subprocess.run(
        ["node", str(script), scenario, json.dumps({"baseUrl": BASE_URL, **parameters})],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=COMMAND_TIMEOUT_SECONDS * 3,
        check=False,
    )
    if result.returncode != 0:
        lines = result.stderr.strip().splitlines()
        reason = next((line for line in lines if "Error" in line), "no error text")
        raise MeasureError(f"browser scenario {scenario} failed: {reason.strip()}")
    samples: list[float] = json.loads(result.stdout)
    return samples
