from pydantic import BaseModel

from feed.schemas.common import EntityId


class SessionRequest(BaseModel):
    user_id: EntityId
