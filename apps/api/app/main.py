import time
import uuid

import structlog
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import (
    ProblemDetailException,
    http_exception_handler,
    problem_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.idempotency import IdempotentReplay, idempotent_replay_handler
from app.core.logging import configure_logging

configure_logging(settings.LOG_LEVEL)

if settings.SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(dsn=settings.SENTRY_DSN, environment=settings.ENVIRONMENT)

logger = structlog.get_logger(__name__)

app = FastAPI(
    title="BrandKotha API",
    description=(
        "Official High-Concurrency Backend API for BrandKotha — Creator & Brand "
        "Freelancing Marketplace across Bangladesh. Engineered with Python 3.12+ and FastAPI."
    ),
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Exception handlers — full RFC 7807 contract: our own domain exceptions,
# FastAPI's validation errors, bare HTTPExceptions, and anything unhandled.
# Starlette's add_exception_handler is typed to take Callable[[Request, Exception], ...];
# our handlers narrow the second parameter to the exact exception they're registered
# for (which is what actually arrives at runtime), so mypy sees this as unsound
# contravariance each time — a known FastAPI/mypy friction point, not a real bug.
app.add_exception_handler(ProblemDetailException, problem_exception_handler)  # type: ignore[arg-type]
app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
app.add_exception_handler(HTTPException, http_exception_handler)  # type: ignore[arg-type]
app.add_exception_handler(IdempotentReplay, idempotent_replay_handler)  # type: ignore[arg-type]
app.add_exception_handler(Exception, unhandled_exception_handler)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


class CorrelationIdMiddleware:
    """Pure ASGI middleware (not `@app.middleware("http")`'s
    BaseHTTPMiddleware) deliberately: BaseHTTPMiddleware's `call_next`
    re-raises an inner exception even after an `Exception` handler has
    already sent its response, which breaks the generic 500 handler below
    for any genuinely unhandled error. A plain ASGI middleware sits
    outside that interaction entirely."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        correlation_id = Headers(scope=scope).get("x-request-id", str(uuid.uuid4()))
        scope.setdefault("state", {})["correlation_id"] = correlation_id
        start_time = time.time()

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.append("X-Request-ID", correlation_id)
                headers.append("X-Process-Time", f"{time.time() - start_time:.4f}s")
            await send(message)

        with structlog.contextvars.bound_contextvars(correlation_id=correlation_id):
            await self.app(scope, receive, send_wrapper)


app.add_middleware(CorrelationIdMiddleware)


# Include API v1 Router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    return {
        "name": settings.APP_NAME,
        "version": "2.0.0",
        "docs": "/docs",
        "status": "healthy",
    }
