"""Shared Redis connection pool (A2) — refresh-token rotation/revocation,
the settings cache, the sliding-window rate limiter, WS tickets (A6) and
the Idempotency-Key cache all go through this one pool rather than each
opening its own connection.
"""

from collections.abc import AsyncGenerator

import redis.asyncio as redis

from app.core.config import settings

_pool = redis.ConnectionPool.from_url(settings.REDIS_URL, decode_responses=True)


def get_redis_client() -> redis.Redis:
    """A pool-backed client is cheap to construct — this is not a new
    TCP connection, just a thin wrapper that borrows one from `_pool`."""
    return redis.Redis(connection_pool=_pool)


async def get_redis() -> AsyncGenerator[redis.Redis, None]:
    yield get_redis_client()
