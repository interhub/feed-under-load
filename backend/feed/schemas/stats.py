from pydantic import BaseModel


class StatsResponse(BaseModel):
    requests: dict[str, int]
