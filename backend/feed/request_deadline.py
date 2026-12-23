import asyncio
import logging

from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# The Next.js server waits 1.5 s for the API; the rest is left for the transport
REQUEST_DEADLINE_SECONDS = 1.3
# Health probes and internal routes live outside this prefix and have no deadline
DEADLINE_PATH_PREFIX = "/api/"
TIMEOUT_DETAIL = "timeout"
DETAIL_BY_PATH = {"/api/feed": "Database unavailable"}

logger = logging.getLogger(__name__)


class RequestDeadlineMiddleware:
    """One deadline over every API request: 503 if no answer has started when it passes."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(DEADLINE_PATH_PREFIX):
            await self.app(scope, receive, send)
            return

        deadline = asyncio.timeout(REQUEST_DEADLINE_SECONDS)

        async def send_within_deadline(message: Message) -> None:
            # A started answer cannot be replaced, so it is no longer cut
            if message["type"] == "http.response.start":
                deadline.reschedule(None)
            await send(message)

        try:
            async with deadline:
                await self.app(scope, receive, send_within_deadline)
        except TimeoutError:
            if not deadline.expired():
                raise
            # The path alone: a public handle or an id may be in it, the query string never is
            logger.warning(
                "Request deadline %s s passed on %s %s",
                REQUEST_DEADLINE_SECONDS,
                scope["method"],
                scope["path"],
            )
            detail = DETAIL_BY_PATH.get(scope["path"], TIMEOUT_DETAIL)
            response = JSONResponse(status_code=503, content={"detail": detail})
            await response(scope, receive, send)
