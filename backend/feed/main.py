from fastapi import FastAPI

from feed.api import health


def create_app() -> FastAPI:
    app = FastAPI(title="Feed")
    app.include_router(health.router)
    return app


app = create_app()
