# /// script
# requires-python = ">=3.13"
# dependencies = ["httpx>=0.29"]
# ///
"""Measure the running stack and write docs/measurements.json; --dry-run only prints requests."""

import argparse
import signal
import subprocess
import sys

import httpx
from cases import measure_cache, measure_early_click, measure_feed, measure_slow_comments
from report import OUTPUT_PATH, Report
from stack import BACKEND_COMMENTS_ARGS, BACKEND_COMMENTS_URL, BASE_URL, MeasureError, check_running
from targets import Target, bypass_post_page, cold_post_page

CASES = (
    ("cache", measure_cache),
    ("slow comments", measure_slow_comments),
    ("early click", measure_early_click),
    ("feed", measure_feed),
)
EXPECTED_ERRORS = (
    MeasureError,
    httpx.HTTPError,
    subprocess.SubprocessError,
    OSError,
    ValueError,
    KeyError,
    IndexError,
    ExceptionGroup,
)
# A dry run has no stack to ask for the latest post
DRY_RUN_POST_ID = 1


def _describe(error: Exception) -> str:
    if isinstance(error, ExceptionGroup):
        error = error.exceptions[0]
    lines = str(error).splitlines()
    return f"{type(error).__name__}: {lines[0] if lines else ''}"


def _print_requests() -> None:
    first_cold, second_cold = (cold_post_page(DRY_RUN_POST_ID) for _ in range(2))
    requests: list[tuple[str, Target]] = [
        ("cache, cold page, run 1", first_cold),
        ("cache, warm page, run 1", first_cold),
        ("cache, cold page, run 2", second_cold),
        ("bypass, post page", bypass_post_page(DRY_RUN_POST_ID)),
        ("slow comments, post page", bypass_post_page(DRY_RUN_POST_ID)),
    ]
    with httpx.Client(base_url=BASE_URL) as client:
        for label, target in requests:
            url = client.build_request("GET", target.path).url
            sys.stdout.write(f"{label}: GET {url} | Cookie: {target.cookie or '(none)'}\n")
    comments_url = BACKEND_COMMENTS_URL.format(post_id=DRY_RUN_POST_ID)
    container = " ".join(("docker", "compose", *BACKEND_COMMENTS_ARGS[:3]))
    for label in ("slow comments, API calls", "slow comments, browser comments call"):
        sys.stdout.write(f"{label}: GET {comments_url} | inside: {container} (past nginx)\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print the requests, send nothing")
    if parser.parse_args().dry_run:
        _print_requests()
        return 0
    # A terminated run must still reset the comments delay and remove its posts
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    try:
        check_running()
    except EXPECTED_ERRORS as error:
        sys.stderr.write(f"Cannot measure: {_describe(error)}\nStart the stack: make up\n")
        return 1

    report = Report()
    for name, measure in CASES:
        sys.stderr.write(f"measuring: {name}\n")
        try:
            measure(report)
        except EXPECTED_ERRORS as error:
            report.add_failure(name, _describe(error))
    report.save()
    report.print_table()
    sys.stdout.write(f"written: {OUTPUT_PATH}\n")
    return 1 if report.has_failures else 0


if __name__ == "__main__":
    sys.exit(main())
