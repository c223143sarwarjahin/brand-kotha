"""`Idempotency-Key` handling (A2).

Scoped by `identity + method + path + body-hash`, 24h TTL. A replay with
the *same* body returns the first response verbatim without re-running
the handler; a replay with a *different* body under the same key is a
409 — the key was supposed to name one specific request, not a bucket.
5xx responses are never cached: a transient failure should be retryable
under the same key, not permanently frozen as the "result."

The cached-replay path raises `IdempotentReplay` rather than returning a
value, because by the time a replay is detected the real handler must
not run at all — `app/core/exceptions.py` registers the handler that
turns it back into the original response.
"""

import hashlib
import json
from dataclasses import dataclass
from typing import Any

import redis.asyncio as redis
import structlog
from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.exceptions import ProblemDetailException

logger = structlog.get_logger(__name__)

_TTL_SECONDS = 24 * 60 * 60


class IdempotentReplay(Exception):
    def __init__(self, body: Any, status_code: int) -> None:
        self.body = body
        self.status_code = status_code


async def idempotent_replay_handler(request: Request, exc: IdempotentReplay) -> JSONResponse:
    """Registered directly from here (not re-exported via
    `app/core/exceptions.py`) to avoid a cross-import cycle: this module
    already imports `ProblemDetailException` from there."""
    return JSONResponse(status_code=exc.status_code, content=exc.body)


@dataclass(frozen=True, slots=True)
class IdempotencyContext:
    _redis: redis.Redis
    _cache_key: str
    _body_hash: str

    async def store(self, response_body: Any, status_code: int) -> None:
        if status_code >= 500:
            return
        payload = {
            "body_hash": self._body_hash,
            "response_body": response_body,
            "status_code": status_code,
        }
        try:
            await self._redis.set(self._cache_key, json.dumps(payload), ex=_TTL_SECONDS)
        except redis.RedisError:
            logger.warning("redis_unavailable_on_idempotency_store", cache_key=self._cache_key)


async def get_idempotency_context(
    request: Request, redis_client: redis.Redis, *, identity: str
) -> IdempotencyContext | None:
    """Call explicitly inside a mutating endpoint — not a bare
    `Depends()` — so the endpoint controls what `identity` means
    (an authenticated user's id, or an IP for a pre-auth endpoint like
    registration)."""
    key = request.headers.get("Idempotency-Key")
    if not key:
        return None

    body = await request.body()
    body_hash = hashlib.sha256(body).hexdigest()
    cache_key = f"idempotency:{identity}:{request.method}:{request.url.path}:{key}"

    try:
        cached_raw = await redis_client.get(cache_key)
    except redis.RedisError:
        logger.warning("redis_unavailable_on_idempotency_read", cache_key=cache_key)
        return IdempotencyContext(_redis=redis_client, _cache_key=cache_key, _body_hash=body_hash)

    if cached_raw is not None:
        cached = json.loads(cached_raw)
        if cached["body_hash"] != body_hash:
            raise ProblemDetailException(
                status_code=409,
                title="Conflict",
                detail="This Idempotency-Key was already used with a different request body.",
            )
        raise IdempotentReplay(cached["response_body"], cached["status_code"])

    return IdempotencyContext(_redis=redis_client, _cache_key=cache_key, _body_hash=body_hash)
