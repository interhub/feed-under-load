from fastapi import APIRouter, Request

from feed.schemas.stats import StatsResponse

router = APIRouter()


@router.get("/internal/stats")
async def read_stats(request: Request) -> StatsResponse:
    return StatsResponse(requests=dict(request.app.state.request_counter))
