"""Addresses of the measured requests: each one chooses what the nginx cache may answer."""

import time
from dataclasses import dataclass

# nginx neither reads nor stores a page for a request with any session cookie, an empty one too
BYPASS_COOKIE = "session="


@dataclass(frozen=True)
class Target:
    path: str
    cookie: str = ""

    @property
    def headers(self) -> dict[str, str]:
        return {"Cookie": self.cookie} if self.cookie else {}


def cold_post_page(post_id: int) -> Target:
    # The cursor is part of the page cache key, and neither the post page nor its middleware
    # branch reads it, so every new value is a cold entry of the same page
    return Target(f"/posts/{post_id}?cursor={time.time_ns()}")


def bypass_post_page(post_id: int) -> Target:
    return Target(f"/posts/{post_id}", BYPASS_COOKIE)
