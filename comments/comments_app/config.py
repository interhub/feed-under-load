import os
from collections.abc import Mapping

from pydantic import BaseModel, Field

MAX_DELAY_MS = 60_000


class CommentsServiceSettings(BaseModel):
    delay_ms: int = Field(default=0, ge=0, le=MAX_DELAY_MS)
    fail_rate: float = Field(default=0.0, ge=0.0, le=1.0)


def load_settings(environment: Mapping[str, str] = os.environ) -> CommentsServiceSettings:
    """Read `COMMENTS_DELAY_MS` and `COMMENTS_FAIL_RATE`; an invalid value stops the start."""
    names = {"delay_ms": "COMMENTS_DELAY_MS", "fail_rate": "COMMENTS_FAIL_RATE"}
    return CommentsServiceSettings.model_validate(
        {field: environment[name] for field, name in names.items() if name in environment}
    )
