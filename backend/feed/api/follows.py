from typing import Annotated
from urllib.parse import parse_qsl

from fastapi import APIRouter, Path, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from pydantic import ValidationError

from feed.api.dependencies import CurrentUser, SessionDependency, SettingsDependency
from feed.schemas.common import MAX_DATABASE_ID
from feed.schemas.follows import FollowRequest, TargetType
from feed.services.follows import follow, unfollow

router = APIRouter()

FORM_CONTENT_TYPE = "application/x-www-form-urlencoded"
FALLBACK_REDIRECT_PATH = "/"
FOLLOW_BODY_SCHEMA = {"schema": FollowRequest.model_json_schema()}


def _is_form(request: Request) -> bool:
    content_type = request.headers.get("content-type", "")
    return content_type.partition(";")[0].strip().lower() == FORM_CONTENT_TYPE


async def _read_follow_request(request: Request) -> FollowRequest:
    body = await request.body()
    try:
        if _is_form(request):
            return FollowRequest.model_validate(dict(parse_qsl(body.decode())))
        return FollowRequest.model_validate_json(body)
    except UnicodeDecodeError as error:
        raise RequestValidationError(
            [{"type": "unicode", "loc": ("body",), "msg": "Body is not valid UTF-8"}]
        ) from error
    except ValidationError as error:
        raise RequestValidationError(error.errors()) from error


@router.post(
    "/api/follows",
    status_code=204,
    responses={303: {"description": "Form request: back to the page"}},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": FOLLOW_BODY_SCHEMA,
                FORM_CONTENT_TYPE: FOLLOW_BODY_SCHEMA,
            },
        }
    },
)
async def create_follow(
    request: Request, user: CurrentUser, session: SessionDependency, settings: SettingsDependency
) -> Response:
    body = await _read_follow_request(request)
    await follow(session, user.id, body.target_type, body.target_id, settings.big_author_threshold)
    if _is_form(request):
        referer = request.headers.get("referer", FALLBACK_REDIRECT_PATH)
        return RedirectResponse(referer, status_code=303)
    return Response(status_code=204)


@router.delete("/api/follows/{target_type}/{target_id}", status_code=204)
async def remove_follow(
    target_type: TargetType,
    target_id: Annotated[int, Path(gt=0, le=MAX_DATABASE_ID)],
    user: CurrentUser,
    session: SessionDependency,
    settings: SettingsDependency,
) -> None:
    await unfollow(session, user.id, target_type, target_id, settings.big_author_threshold)
