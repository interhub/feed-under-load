import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

from feed.services.errors import (
    ConflictError,
    DomainError,
    ForbiddenError,
    InvalidRequestError,
    NotFoundError,
)

logger = logging.getLogger(__name__)

DOMAIN_STATUS_CODES: dict[type[DomainError], int] = {
    NotFoundError: 404,
    ForbiddenError: 403,
    ConflictError: 409,
    InvalidRequestError: 422,
}


def _database_unavailable(request: Request, error: Exception) -> JSONResponse:
    logger.error("Database unavailable on %s: %s", request.url.path, type(error).__name__)
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


async def handle_domain_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, DomainError)
    return JSONResponse(
        status_code=DOMAIN_STATUS_CODES[type(error)], content={"detail": str(error)}
    )


async def handle_validation_error(request: Request, error: Exception) -> JSONResponse:
    """Answer without echoing the input: a lone surrogate or NaN cannot be serialized."""
    assert isinstance(error, RequestValidationError)
    detail = [
        {"type": item["type"], "loc": item["loc"], "msg": item["msg"]} for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})


async def handle_connection_error(request: Request, error: Exception) -> JSONResponse:
    return _database_unavailable(request, error)


async def handle_driver_error(request: Request, error: Exception) -> JSONResponse:
    """Answer 503 for a lost connection; any other database error stays a server error."""
    assert isinstance(error, DBAPIError)
    if error.connection_invalidated or isinstance(error, InterfaceError | OperationalError):
        return _database_unavailable(request, error)
    raise error


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, handle_domain_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    # Refused, unresolved and timed out connections reach us as OSError subclasses
    app.add_exception_handler(OSError, handle_connection_error)
    app.add_exception_handler(PoolTimeoutError, handle_connection_error)
    app.add_exception_handler(DBAPIError, handle_driver_error)
