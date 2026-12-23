import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

import httpx
from pydantic import BaseModel, ValidationError

from feed.clients.circuit_breaker import CircuitBreaker, CircuitBreakerSettings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CommentsClientSettings:
    connect_timeout_seconds: float = 0.2
    read_timeout_seconds: float = 0.8
    write_timeout_seconds: float = 0.2
    pool_timeout_seconds: float = 0.1
    total_deadline_seconds: float = 1.0
    retry_min_remaining_seconds: float = 0.4
    breaker: CircuitBreakerSettings = field(default_factory=CircuitBreakerSettings)


class Comment(BaseModel):
    id: int
    author_name: str
    text: str
    created_at: datetime


class _CommentsPayload(BaseModel):
    items: list[Comment]


@dataclass(frozen=True)
class CommentsResult:
    status: Literal["ok", "unavailable"]
    items: tuple[Comment, ...] = ()


_UNAVAILABLE = CommentsResult(status="unavailable")


class CommentsClient:
    """Reads comments of a post. One instance per process keeps the breaker state."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        settings: CommentsClientSettings | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        """`http_client` carries the base URL of the comments service; its owner closes it."""
        self._http_client = http_client
        self._settings = settings or CommentsClientSettings()
        self._breaker = breaker or CircuitBreaker(self._settings.breaker)
        self._timeout = httpx.Timeout(
            connect=self._settings.connect_timeout_seconds,
            read=self._settings.read_timeout_seconds,
            write=self._settings.write_timeout_seconds,
            pool=self._settings.pool_timeout_seconds,
        )

    async def fetch(self, post_id: int) -> CommentsResult:
        permit = self._breaker.acquire()
        if permit is None:
            return _UNAVAILABLE
        try:
            items = await self._request_within_deadline(post_id)
        except asyncio.CancelledError:
            self._breaker.release(permit)
            raise
        except (TimeoutError, httpx.HTTPError, ValidationError) as error:
            self._breaker.record(permit, succeeded=False)
            logger.warning("comments unavailable post_id=%s error=%r", post_id, error)
            return _UNAVAILABLE
        except Exception:
            self._breaker.record(permit, succeeded=False)
            raise
        self._breaker.record(permit, succeeded=True)
        return CommentsResult(status="ok", items=items)

    async def _request_within_deadline(self, post_id: int) -> tuple[Comment, ...]:
        loop = asyncio.get_running_loop()
        deadline_at = loop.time() + self._settings.total_deadline_seconds
        # httpx limits each pause between reads, so the whole call needs its own deadline.
        async with asyncio.timeout(self._settings.total_deadline_seconds):
            try:
                return await self._request(post_id)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                if deadline_at - loop.time() < self._settings.retry_min_remaining_seconds:
                    raise
                logger.info("comments connect failed, retrying post_id=%s", post_id)
                return await self._request(post_id)

    async def _request(self, post_id: int) -> tuple[Comment, ...]:
        response = await self._http_client.get(
            "/comments", params={"post_id": post_id}, timeout=self._timeout
        )
        response.raise_for_status()
        return tuple(_CommentsPayload.model_validate_json(response.content).items)
