import redis.asyncio as redis
from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from sqlalchemy import text

from app.core.config import settings
from app.core.database import AsyncSessionLocal

router = APIRouter(prefix="/health", tags=["Health & Observability"])


class HealthResponse(BaseModel):
    status: str
    service: str = "brandkotha-api"


class ReadinessResponse(HealthResponse):
    database: str
    cache: str


@router.get("/live", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def liveness_probe() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadinessResponse)
async def readiness_probe(response: Response) -> ReadinessResponse:
    db_ok = await _check_database()
    cache_ok = await _check_redis()

    if not (db_ok and cache_ok):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if (db_ok and cache_ok) else "degraded",
        database="ok" if db_ok else "unreachable",
        cache="ok" if cache_ok else "unreachable",
    )


async def _check_database() -> bool:
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


async def _check_redis() -> bool:
    client = redis.from_url(settings.REDIS_URL)
    try:
        return bool(await client.ping())
    except Exception:
        return False
    finally:
        await client.aclose()
