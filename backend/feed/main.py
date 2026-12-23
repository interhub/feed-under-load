import asyncio
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from feed.api import comments, feed, follows, health, posts, session, stats, users
from feed.api.errors import register_error_handlers
from feed.cache import REQUEST_SOCKET_TIMEOUT_SECONDS, create_redis
from feed.clients.comments_client import CommentsClient
from feed.config import Settings, get_settings
from feed.db import (
    REQUEST_QUERY_TIMEOUT_SECONDS,
    create_engine,
    create_session_factory,
    upgrade_schema,
)
from feed.request_deadline import RequestDeadlineMiddleware
from feed.request_stats import RequestStatsMiddleware
from feed.seed import seed_demo_data


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings or get_settings()
        await asyncio.to_thread(upgrade_schema, app.state.settings.database_url)
        engine = create_engine(app.state.settings.database_url, REQUEST_QUERY_TIMEOUT_SECONDS)
        app.state.redis = create_redis(app.state.settings.redis_url, REQUEST_SOCKET_TIMEOUT_SECONDS)
        try:
            app.state.session_factory = create_session_factory(engine)
            if app.state.settings.seed_demo:
                await seed_demo_data(app.state.session_factory)
            async with httpx.AsyncClient(base_url=app.state.settings.comments_url) as http_client:
                app.state.comments_client = CommentsClient(http_client)
                yield
        finally:
            await app.state.redis.aclose()
            await engine.dispose()

    app = FastAPI(title="Feed", lifespan=lifespan)
    app.state.request_counter = Counter()
    app.add_middleware(RequestDeadlineMiddleware)
    app.add_middleware(RequestStatsMiddleware, counter=app.state.request_counter)
    register_error_handlers(app)
    for module in (health, session, users, posts, comments, follows, feed, stats):
        app.include_router(module.router)
    return app


app = create_app()
