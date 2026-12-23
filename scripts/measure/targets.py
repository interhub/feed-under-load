"""Addresses of the measured requests: each one chooses what the nginx cache may answer."""

import time
from dataclasses import dataclass

# nginx neither reads nor stores a page for a request with any session cookie, an empty one too
BYPASS_COOKIE = "session="
NONCE_BITS = 64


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


def fresh_comments(post_id: int) -> Target:
    """An address of the comments of a post that the cache has not seen.

    The comments cache ignores cookies and arguments and is keyed by the path as sent. The post
    id is therefore padded with zeros, each written as "0" or "%30" after the bits of a clock
    value: the backend reads the same number, nginx sees a new key.
    """
    bits = format(time.time_ns(), f"0{NONCE_BITS}b")
    padding = "".join("%30" if bit == "1" else "0" for bit in bits)
    return Target(f"/api/posts/{padding}{post_id}/comments", BYPASS_COOKIE)
