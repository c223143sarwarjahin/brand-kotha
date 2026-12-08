import uuid
from typing import Any

import structlog
from fastapi import HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = structlog.get_logger(__name__)


class ProblemDetailException(Exception):
    def __init__(
        self,
        status_code: int,
        title: str,
        detail: str,
        type_uri: str = "about:blank",
        extra: dict[str, Any] | None = None,
    ):
        self.status_code = status_code
        self.title = title
        self.detail = detail
        self.type_uri = type_uri
        self.extra = extra or {}


def _correlation_id(request: Request) -> str:
    return getattr(request.state, "correlation_id", None) or request.headers.get(
        "X-Request-ID", str(uuid.uuid4())
    )


def _problem_response(
    request: Request,
    *,
    status_code: int,
    title: str,
    detail: str,
    type_uri: str = "about:blank",
    extra: dict[str, Any] | None = None,
) -> JSONResponse:
    payload = {
        "type": type_uri,
        "title": title,
        "status": status_code,
        "detail": detail,
        "instance": str(request.url.path),
        "correlation_id": _correlation_id(request),
        **(extra or {}),
    }
    return JSONResponse(status_code=status_code, content=payload)


async def problem_exception_handler(request: Request, exc: ProblemDetailException) -> JSONResponse:
    return _problem_response(
        request,
        status_code=exc.status_code,
        title=exc.title,
        detail=exc.detail,
        type_uri=exc.type_uri,
        extra=exc.extra,
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # A `@field_validator` that raises a bare `ValueError` (e.g. password
    # complexity, role-not-admin) ends up with that exception instance
    # inside `ctx` — pydantic doesn't serialize it, so this has to go
    # through `jsonable_encoder` rather than straight into `JSONResponse`.
    return _problem_response(
        request,
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        title="Validation Error",
        detail="One or more fields failed validation.",
        extra={"errors": jsonable_encoder(exc.errors())},
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    import http.client

    title = http.client.responses.get(exc.status_code, "HTTP Error")
    return _problem_response(
        request,
        status_code=exc.status_code,
        title=title,
        detail=str(exc.detail),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "unhandled_exception", correlation_id=_correlation_id(request), path=request.url.path
    )
    return _problem_response(
        request,
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        title="Internal Server Error",
        detail="An unexpected error occurred. Reference the correlation_id when reporting this.",
    )
