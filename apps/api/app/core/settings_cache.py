"""Read-through Redis cache for `platform_settings` (A2).

Without this, `require_active_membership` would be a Postgres round trip
on every single authenticated request — the paywall guard is on the hot
path for almost everything once `charge_enabled` is on. `PATCH
/admin/settings` (A8) calls `invalidate_platform_settings_cache` in the
same transaction as its write; the short TTL below is only a backstop
for whatever that invalidation misses (a second admin process, a
manual DB edit).
"""

import json
from dataclasses import asdict, dataclass
from decimal import Decimal

import redis.asyncio as redis
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.settings import PlatformSettings

logger = structlog.get_logger(__name__)

_CACHE_KEY = "platform_settings:cache"
_CACHE_TTL_SECONDS = 30


@dataclass(frozen=True, slots=True)
class PlatformSettingsSnapshot:
    charge_enabled: bool
    commission_pct: str
    lead_fee_bdt: int
    creator_membership_bdt: int
    brand_membership_bdt: int
    brand_premium_bdt: int
    profile_boost_bdt: int
    campaign_boost_bdt: int
    sponsored_banner_bdt: int
    verified_badge_bdt: int

    @classmethod
    def from_row(cls, row: PlatformSettings) -> "PlatformSettingsSnapshot":
        return cls(
            charge_enabled=row.charge_enabled,
            commission_pct=str(row.commission_pct),
            lead_fee_bdt=row.lead_fee_bdt,
            creator_membership_bdt=row.creator_membership_bdt,
            brand_membership_bdt=row.brand_membership_bdt,
            brand_premium_bdt=row.brand_premium_bdt,
            profile_boost_bdt=row.profile_boost_bdt,
            campaign_boost_bdt=row.campaign_boost_bdt,
            sponsored_banner_bdt=row.sponsored_banner_bdt,
            verified_badge_bdt=row.verified_badge_bdt,
        )

    def commission_pct_decimal(self) -> Decimal:
        return Decimal(self.commission_pct)


async def get_cached_platform_settings(
    db: AsyncSession, redis_client: redis.Redis
) -> PlatformSettingsSnapshot:
    try:
        cached = await redis_client.get(_CACHE_KEY)
        if cached is not None:
            return PlatformSettingsSnapshot(**json.loads(cached))
    except redis.RedisError:
        logger.warning("redis_unavailable_on_settings_cache_read")

    row = await db.get(PlatformSettings, 1)
    if row is None:
        raise RuntimeError(
            "platform_settings singleton row (id=1) is missing — run `make seed` "
            "or `alembic upgrade head`."
        )
    snapshot = PlatformSettingsSnapshot.from_row(row)

    try:
        await redis_client.set(_CACHE_KEY, json.dumps(asdict(snapshot)), ex=_CACHE_TTL_SECONDS)
    except redis.RedisError:
        logger.warning("redis_unavailable_on_settings_cache_write")

    return snapshot


async def invalidate_platform_settings_cache(redis_client: redis.Redis) -> None:
    try:
        await redis_client.delete(_CACHE_KEY)
    except redis.RedisError:
        logger.warning("redis_unavailable_on_settings_cache_invalidate")
