from enum import StrEnum

from pydantic import BaseModel

from feed.schemas.common import EntityId


class TargetType(StrEnum):
    AUTHOR = "author"
    CATEGORY = "category"


class FollowRequest(BaseModel):
    target_type: TargetType
    target_id: EntityId
