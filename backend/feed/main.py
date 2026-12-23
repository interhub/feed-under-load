import asyncio
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from feed.api import follows, health, posts, session, stats, users
from feed.api.errors import register_error_handlers
from feed.config import Settings, get_settings
from feed.db import create_engine, create_session_factory, upgrade_schema
from feed.request_stats import RequestStatsMiddleware
from feed.seed import seed_demo_data


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings or get_settings()
        await asyncio.to_thread(upgrade_schema, app.state.settings.database_url)
        engine = create_engine(app.state.settings.database_url)
        try:
            app.state.session_factory = create_session_factory(engine)
            if app.state.settings.seed_demo:
                await seed_demo_data(app.state.session_factory)
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title="Feed", lifespan=lifespan)
    app.state.request_counter = Counter()
    app.add_middleware(RequestStatsMiddleware, counter=app.state.request_counter)
    register_error_handlers(app)
    for module in (health, session, users, posts, follows, stats):
        app.include_router(module.router)
    return app


app = create_app()
