from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://feed:feed@localhost:5432/feed"
    redis_url: str = "redis://localhost:6379/0"
    comments_url: str = "http://localhost:8001"
    session_secret: SecretStr = Field(min_length=16)
    session_cookie_secure: bool = False
    seed_demo: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
