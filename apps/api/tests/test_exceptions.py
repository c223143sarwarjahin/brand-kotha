"""The full RFC 7807 contract (A0): our own domain exception, FastAPI's
validation errors, bare HTTPExceptions, and anything unhandled must all
come back as a problem+json body with a correlation_id — previously only
ProblemDetailException was mapped.
"""

import json

from fastapi import HTTPException

from app.core.exceptions import ProblemDetailException, unhandled_exception_handler
from app.main import app


async def test_problem_detail_exception_shape(client):
    @app.get("/__test/problem-detail")
    async def _raise_problem_detail():
        raise ProblemDetailException(status_code=409, title="Conflict", detail="already exists")

    response = await client.get("/__test/problem-detail")
    assert response.status_code == 409
    body = response.json()
    assert body["title"] == "Conflict"
    assert body["detail"] == "already exists"
    assert "correlation_id" in body


async def test_validation_error_shape(client):
    @app.post("/__test/validation")
    async def _validate(count: int):
        return {"count": count}

    response = await client.post("/__test/validation", params={"count": "not-an-int"})
    assert response.status_code == 422
    body = response.json()
    assert body["title"] == "Validation Error"
    assert "errors" in body
    assert "correlation_id" in body


async def test_bare_http_exception_shape(client):
    @app.get("/__test/http-exception")
    async def _raise_http_exception():
        raise HTTPException(status_code=404, detail="not found here")

    response = await client.get("/__test/http-exception")
    assert response.status_code == 404
    body = response.json()
    assert body["detail"] == "not found here"
    assert "correlation_id" in body


async def test_unhandled_exception_returns_500_problem_detail():
    """Starlette's ServerErrorMiddleware sends the handler's response to
    the real ASGI `send` and *then* always re-raises the original
    exception (by design, so a real server can still log it) — httpx's
    ASGITransport propagates that re-raise instead of swallowing it like
    Starlette's own TestClient does, so this exercises the handler
    directly rather than round-tripping through the transport."""
    from starlette.requests import Request

    request = Request(scope={"type": "http", "method": "GET", "path": "/", "headers": []})
    response = await unhandled_exception_handler(request, RuntimeError("boom"))

    assert response.status_code == 500
    body = json.loads(response.body)
    assert body["status"] == 500
    assert "correlation_id" in body
