# /// script
# requires-python = ">=3.13"
# dependencies = ["httpx>=0.29"]
# ///
"""Measure the running stack and write docs/measurements.json."""

import signal
import subprocess
import sys

import httpx
from cases import measure_cache, measure_early_click, measure_feed, measure_slow_comments
from report import OUTPUT_PATH, Report
from stack import MeasureError, check_running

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


def _describe(error: Exception) -> str:
    if isinstance(error, ExceptionGroup):
        error = error.exceptions[0]
    lines = str(error).splitlines()
    return f"{type(error).__name__}: {lines[0] if lines else ''}"


def main() -> int:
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
