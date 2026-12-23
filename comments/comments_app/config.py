import os
from collections.abc import Mapping
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

MAX_DELAY_MS = 60_000
DEFAULT_SLOW_DELAY_MS = 3_000


class CommentsServiceSettings(BaseModel):
    delay_ms: int = Field(default=0, ge=0, le=MAX_DELAY_MS)
    fail_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    slow_post_ids: frozenset[Annotated[int, Field(ge=1)]] = frozenset()
    slow_delay_ms: int = Field(default=DEFAULT_SLOW_DELAY_MS, ge=0, le=MAX_DELAY_MS)

    @field_validator("slow_post_ids", mode="before")
    @classmethod
    def split_post_ids(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        return [part.strip() for part in value.split(",")] if value.strip() else []


def load_settings(environment: Mapping[str, str] = os.environ) -> CommentsServiceSettings:
    """Read the `COMMENTS_*` variables; an invalid value stops the start."""
    names = {
        "delay_ms": "COMMENTS_DELAY_MS",
        "fail_rate": "COMMENTS_FAIL_RATE",
        "slow_post_ids": "COMMENTS_SLOW_POST_IDS",
        "slow_delay_ms": "COMMENTS_SLOW_DELAY_MS",
    }
    return CommentsServiceSettings.model_validate(
        {field: environment[name] for field, name in names.items() if name in environment}
    )
