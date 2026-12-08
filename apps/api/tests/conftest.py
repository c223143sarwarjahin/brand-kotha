"""The test harness (A0) — the single most load-bearing deliverable in the
implementation plan. Every other module's tests build on these fixtures:
a real Postgres test database migrated once per session, a per-test
transaction that rolls back so tests never see each other's data, the
`get_db` dependency override, per-role authenticated `AsyncClient`
fixtures, and `fakeredis` wiring for anything that touches Redis.
"""

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path

# Point at a dedicated test database BEFORE anything imports app.core.config,
# so the Settings() singleton never touches the dev database.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://brandkotha_user:brandkotha_secret_password@localhost:5432/brandkotha_test",
)
os.environ.setdefault(
    "SYNC_DATABASE_URL",
    "postgresql://brandkotha_user:brandkotha_secret_password@localhost:5432/brandkotha_test",
)
os.environ.setdefault("ENVIRONMENT", "test")
# Otherwise a local `.env` with EMAIL_PROVIDER=mailpit leaks into the test
# process and every test that triggers a background email send quietly
# fires real SMTP traffic at the dev Mailpit inbox.
os.environ.setdefault("EMAIL_PROVIDER", "console")

import fakeredis.aioredis
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import get_db
from app.core.redis import get_redis
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.application import Application, ApplicationStatus
from app.models.brand_profile import BrandProfile
from app.models.campaign import Campaign, CampaignStatus, CampaignType
from app.models.profile import PlatformEnum, Profile
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole, UserStatus

API_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session", autouse=True)
def _apply_migrations() -> None:
    """Runs `alembic upgrade head` against the test database exactly once
    per test session. Idempotent — safe even if the schema is already current."""
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=API_DIR,
        env=os.environ.copy(),
        check=True,
    )


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """One real connection per test, wrapped in an outer transaction that
    is always rolled back — so a test (or the code under test calling
    `session.commit()`) can never leak state into the next test.
    `join_transaction_mode="create_savepoint"` is SQLAlchemy 2.0's own
    answer to "the code under test calls commit()": every commit becomes
    a SAVEPOINT release, and a fresh SAVEPOINT reopens automatically, so
    the outer transaction is still the only thing a final rollback needs
    to undo."""
    engine = create_async_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
    connection = await engine.connect()
    outer_transaction = await connection.begin()
    session = AsyncSession(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )

    try:
        yield session
    finally:
        await session.close()
        await outer_transaction.rollback()
        await connection.close()
        await engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def platform_settings(db_session: AsyncSession) -> PlatformSettings:
    """The singleton `platform_settings` row — in production it's created
    by `make seed`/`create_admin`, never by a migration, so the test DB
    never has it unless a fixture puts it there. Autouse: `require_active_
    membership` (A2) and billing (A7) both depend on this row existing
    the moment `charge_enabled` is read, for every authenticated request."""
    row = PlatformSettings(id=1)
    db_session.add(row)
    await db_session.flush()
    return row


@pytest_asyncio.fixture
async def fake_redis() -> AsyncGenerator[fakeredis.aioredis.FakeRedis, None]:
    # decode_responses=True to match the real pool (app/core/redis.py) —
    # without it every value round-trips as bytes, which silently breaks
    # any `str == str` comparison against what a route decoded (e.g. the
    # refresh-token rotation check), making every call look like reuse.
    redis_client = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield redis_client
    await redis_client.aclose()


@pytest_asyncio.fixture
async def client(
    db_session: AsyncSession, fake_redis: fakeredis.aioredis.FakeRedis
) -> AsyncGenerator[AsyncClient, None]:
    """Unauthenticated ASGI client wired to the per-test transaction and a
    fake Redis — every route that depends on `get_redis` (rate limiting,
    idempotency, token rotation, the settings cache) works under test
    without a real Redis server."""

    async def _get_db_override() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    async def _get_redis_override() -> AsyncGenerator[fakeredis.aioredis.FakeRedis, None]:
        yield fake_redis

    app.dependency_overrides[get_db] = _get_db_override
    app.dependency_overrides[get_redis] = _get_redis_override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Data factories — one source of truth, shared by every module's tests.
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
def user_factory(
    db_session: AsyncSession,
) -> Callable[..., Awaitable[User]]:
    async def _create(
        *,
        role: UserRole = UserRole.CREATOR,
        email: str | None = None,
        password: str = "Test1234!",
        status: UserStatus = UserStatus.ACTIVE,
        verified: bool = True,
    ) -> User:
        user = User(
            email=email or f"{role.value.lower()}.{uuid.uuid4().hex[:10]}@example.com",
            password_hash=get_password_hash(password),
            role=role,
            status=status,
            email_verified_at=datetime.now(UTC) if verified else None,
        )
        db_session.add(user)
        await db_session.flush()
        return user

    return _create


@pytest_asyncio.fixture
def profile_factory(
    db_session: AsyncSession,
) -> Callable[..., Awaitable[Profile]]:
    async def _create(
        *,
        user: User,
        niche: str = "Beauty",
        platform: PlatformEnum = PlatformEnum.INSTAGRAM,
        followers_count: int = 25_000,
        rate_or_budget_bdt: int = 10_000,
        handle: str | None = None,
    ) -> Profile:
        profile = Profile(
            id=user.id,
            display_name=user.email.split("@")[0],
            handle=handle or f"@{uuid.uuid4().hex[:12]}",
            niche=niche,
            platform=platform,
            followers_count=followers_count,
            rate_or_budget_bdt=rate_or_budget_bdt,
        )
        db_session.add(profile)
        await db_session.flush()
        return profile

    return _create


@pytest_asyncio.fixture
def brand_profile_factory(
    db_session: AsyncSession,
) -> Callable[..., Awaitable[BrandProfile]]:
    async def _create(
        *,
        user: User,
        brand_name: str | None = None,
        industry: str = "Beauty",
        budget_min_bdt: int = 5_000,
        budget_max_bdt: int = 25_000,
    ) -> BrandProfile:
        brand_profile = BrandProfile(
            id=user.id,
            brand_name=brand_name or user.email.split("@")[0],
            industry=industry,
            budget_min_bdt=budget_min_bdt,
            budget_max_bdt=budget_max_bdt,
        )
        db_session.add(brand_profile)
        await db_session.flush()
        return brand_profile

    return _create


@pytest_asyncio.fixture
def campaign_factory(
    db_session: AsyncSession,
) -> Callable[..., Awaitable[Campaign]]:
    async def _create(
        *,
        brand: User,
        title: str = "Sample Campaign",
        category: str = "Beauty",
        platform: PlatformEnum = PlatformEnum.INSTAGRAM,
        budget_bdt: int = 10_000,
        status: CampaignStatus = CampaignStatus.OPEN,
    ) -> Campaign:
        campaign = Campaign(
            brand_id=brand.id,
            title=title,
            category=category,
            platform=platform,
            budget_bdt=budget_bdt,
            deliverables=["1 Reel", "2 Stories"],
            campaign_type=CampaignType.PAID_PROMO,
            status=status,
        )
        db_session.add(campaign)
        await db_session.flush()
        return campaign

    return _create


@pytest_asyncio.fixture
def application_factory(
    db_session: AsyncSession,
) -> Callable[..., Awaitable[Application]]:
    async def _create(
        *,
        campaign: Campaign,
        creator: User,
        proposed_rate_bdt: int = 10_000,
        match_score: int = 100,
        status: ApplicationStatus = ApplicationStatus.PENDING,
    ) -> Application:
        application = Application(
            campaign_id=campaign.id,
            creator_id=creator.id,
            proposed_rate_bdt=proposed_rate_bdt,
            pitch_message="I would love to work on this campaign.",
            match_score=match_score,
            status=status,
        )
        db_session.add(application)
        await db_session.flush()
        return application

    return _create


# ---------------------------------------------------------------------------
# Per-role authenticated AsyncClient fixtures.
# ---------------------------------------------------------------------------


async def _authed_client(
    db_session: AsyncSession, fake_redis: fakeredis.aioredis.FakeRedis, user: User
) -> AsyncGenerator[AsyncClient, None]:
    async def _get_db_override() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    async def _get_redis_override() -> AsyncGenerator[fakeredis.aioredis.FakeRedis, None]:
        yield fake_redis

    app.dependency_overrides[get_db] = _get_db_override
    app.dependency_overrides[get_redis] = _get_redis_override
    token = create_access_token(subject=user.id, role=user.role.value)
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as async_client:
        yield async_client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def creator_user(
    user_factory: Callable[..., Awaitable[User]],
    profile_factory: Callable[..., Awaitable[Profile]],
) -> User:
    # Every CREATOR has a Profile row from the moment they register (A2) —
    # mirrored here so every module's tests see the same invariant real
    # traffic does, rather than each test file re-deriving it ad hoc.
    user = await user_factory(role=UserRole.CREATOR)
    await profile_factory(user=user)
    return user


@pytest_asyncio.fixture
async def creator_client(
    db_session: AsyncSession, fake_redis: fakeredis.aioredis.FakeRedis, creator_user: User
) -> AsyncGenerator[AsyncClient, None]:
    async for c in _authed_client(db_session, fake_redis, creator_user):
        yield c


@pytest_asyncio.fixture
async def brand_user(
    user_factory: Callable[..., Awaitable[User]],
    brand_profile_factory: Callable[..., Awaitable[BrandProfile]],
) -> User:
    user = await user_factory(role=UserRole.BRAND)
    await brand_profile_factory(user=user)
    return user


@pytest_asyncio.fixture
async def brand_client(
    db_session: AsyncSession, fake_redis: fakeredis.aioredis.FakeRedis, brand_user: User
) -> AsyncGenerator[AsyncClient, None]:
    async for c in _authed_client(db_session, fake_redis, brand_user):
        yield c


@pytest_asyncio.fixture
async def second_brand_user(
    user_factory: Callable[..., Awaitable[User]],
    brand_profile_factory: Callable[..., Awaitable[BrandProfile]],
) -> User:
    user = await user_factory(role=UserRole.BRAND)
    await brand_profile_factory(user=user)
    return user


@pytest_asyncio.fixture
async def second_brand_client(
    db_session: AsyncSession, fake_redis: fakeredis.aioredis.FakeRedis, second_brand_user: User
) -> AsyncGenerator[AsyncClient, None]:
    async for c in _authed_client(db_session, fake_redis, second_brand_user):
        yield c


@pytest_asyncio.fixture
async def admin_user(user_factory: Callable[..., Awaitable[User]]) -> User:
    return await user_factory(role=UserRole.ADMIN)


@pytest_asyncio.fixture
async def admin_client(
    db_session: AsyncSession, fake_redis: fakeredis.aioredis.FakeRedis, admin_user: User
) -> AsyncGenerator[AsyncClient, None]:
    async for c in _authed_client(db_session, fake_redis, admin_user):
        yield c
