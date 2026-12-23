from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from feed.schemas.common import EntityId
from feed.schemas.users import AuthorResponse

POST_TEXT_MAX_CHARS = 5000
MEDIA_URL_MAX_CHARS = 2000
POST_CATEGORIES_MAX_COUNT = 10
# PostgreSQL text cannot store the NUL character
TEXT_PATTERN = r"^[^\x00]*$"
MEDIA_URL_PATTERN = r"^https?://[^\s\x00]+$"

PostText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=POST_TEXT_MAX_CHARS,
        pattern=TEXT_PATTERN,
    ),
]
MediaUrl = Annotated[
    str, StringConstraints(max_length=MEDIA_URL_MAX_CHARS, pattern=MEDIA_URL_PATTERN)
]


class PostCreateRequest(BaseModel):
    text: PostText
    media_url: MediaUrl
    category_ids: list[EntityId] = Field(min_length=1, max_length=POST_CATEGORIES_MAX_COUNT)


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    media_url: str
    created_at: datetime
    author: AuthorResponse
    categories: list[CategoryResponse]
