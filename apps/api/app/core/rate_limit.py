"""Custom Redis sliding-window rate limiter (A2).

Not `slowapi`: it can't limit WebSocket connections (A6 needs that),
forces a `request` parameter into every dependency signature whether or
not the handler wants one, and can't express "30 pitches/day *per
creator*" — a per-identity quota, not a per-route one.

Sliding-window-log via a Redis sorted set: every call's timestamp is a
member, scored by itself; `ZREMRANGEBYSCORE` evicts anything outside the
window before `ZCARD` counts what's left. Falls back to an in-process
window when Redis is unreachable — this keeps `make dev-no-redis`
working (see the Makefile's own fencing comment on that target) but
must never be relied on in a deployed environment: it does not
coordinate across workers or processes.
"""

import time
import uuid
from collections import defaultdict, deque

import redis.asyncio as redis
import structlog
from fastapi import Depends, Request

from app.core.exceptions import ProblemDetailException
from app.core.redis import get_redis

logger = structlog.get_logger(__name__)

_in_memory_windows: dict[str, deque[float]] = defaultdict(deque)


def _check_in_memory(key: str, limit: int, window_seconds: int) -> int:
    now = time.time()
    window = _in_memory_windows[key]
    while window and window[0] <= now - window_seconds:
        window.popleft()
    window.append(now)
    return len(window)


async def _check_redis(redis_client: redis.Redis, key: str, limit: int, window_seconds: int) -> int:
    redis_key = f"ratelimit:{key}"
    now = time.time()
    async with redis_client.pipeline(transaction=True) as pipe:
        pipe.zremrangebyscore(redis_key, 0, now - window_seconds)
        pipe.zadd(redis_key, {str(uuid.uuid4()): now})
        pipe.zcard(redis_key)
        pipe.expire(redis_key, window_seconds)
        results = await pipe.execute()
    return int(results[2])


async def enforce_rate_limit(
    redis_client: redis.Redis, *, key: str, limit: int, window_seconds: int
) -> None:
    try:
        count = await _check_redis(redis_client, key, limit, window_seconds)
    except redis.RedisError:
        logger.warning("redis_unavailable_falling_back_to_in_memory_rate_limit", key=key)
        count = _check_in_memory(key, limit, window_seconds)

    if count > limit:
        raise ProblemDetailException(
            status_code=429,
            title="Too Many Requests",
            detail=f"Rate limit exceeded: {limit} requests per {window_seconds}s.",
        )


def rate_limit(*, limit: int, window_seconds: int, scope: str):
    """FastAPI dependency factory. `scope` names the limiter
    (e.g. "login", "register") and the per-request identity defaults to
    the client IP — pass a different `key_func` via `rate_limit_by` when
    the quota is per-user instead (e.g. the per-creator pitch quota)."""

    async def dependency(request: Request, redis_client: redis.Redis = Depends(get_redis)) -> None:
        client_ip = request.client.host if request.client else "unknown"
        await enforce_rate_limit(
            redis_client, key=f"{scope}:{client_ip}", limit=limit, window_seconds=window_seconds
        )

    return dependency
