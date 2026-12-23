from pydantic import BaseModel, ConfigDict


class AuthorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    handle: str
    name: str
    avatar_url: str


class UserResponse(AuthorResponse):
    bio: str
    cover_url: str | None
    followers_count: int
    is_following: bool
