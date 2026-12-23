import asyncio
import random
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

from comments_app.config import MAX_DELAY_MS, CommentsServiceSettings, load_settings
from comments_app.fake_comments import Comment, build_comments

MS_PER_SECOND = 1000


class HealthResponse(BaseModel):
    status: str


class CommentsResponse(BaseModel):
    items: list[Comment]


class DelayBody(BaseModel):
    ms: int = Field(ge=0, le=MAX_DELAY_MS)


def create_app(settings: CommentsServiceSettings | None = None) -> FastAPI:
    settings = settings or load_settings()
    delay = DelayBody(ms=settings.delay_ms)
    application = FastAPI(title="Comments")

    @application.get("/health")
    async def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @application.get("/comments")
    async def list_comments(post_id: Annotated[int, Query(ge=1)]) -> CommentsResponse:
        is_slow_post = post_id in settings.slow_post_ids
        delay_ms = settings.slow_delay_ms if is_slow_post else delay.ms
        await asyncio.sleep(delay_ms / MS_PER_SECOND)
        if random.random() < settings.fail_rate:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "comments are unavailable")
        return CommentsResponse(items=build_comments(post_id))

    @application.get("/admin/delay")
    async def read_delay() -> DelayBody:
        return delay

    @application.post("/admin/delay")
    async def change_delay(body: DelayBody) -> DelayBody:
        delay.ms = body.ms
        return delay

    return application


app = create_app()
