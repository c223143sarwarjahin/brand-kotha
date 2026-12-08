"""A1 exit gate, automated: `seed()` and `create_admin()` must be
idempotent — running them again must not duplicate or error."""

from sqlalchemy import func, select

from app.db.create_admin import create_admin
from app.db.seed import seed
from app.models.application import Application
from app.models.settings import PlatformSettings
from app.models.user import User


async def _table_counts(db_session):
    user_count = await db_session.scalar(select(func.count()).select_from(User))
    application_count = await db_session.scalar(select(func.count()).select_from(Application))
    return user_count, application_count


async def test_seed_is_idempotent(db_session):
    await seed(db_session)
    first_counts = await _table_counts(db_session)

    await seed(db_session)
    second_counts = await _table_counts(db_session)

    await seed(db_session)
    third_counts = await _table_counts(db_session)

    assert first_counts == second_counts == third_counts
    assert first_counts[0] > 0  # sanity: it actually created users


async def test_seed_creates_the_singleton_platform_settings(db_session):
    await seed(db_session)
    settings_row = await db_session.get(PlatformSettings, 1)
    assert settings_row is not None
    assert settings_row.charge_enabled is False


async def test_create_admin_is_idempotent(db_session, monkeypatch):
    monkeypatch.setattr("app.db.create_admin.AsyncSessionLocal", lambda: _SessionProxy(db_session))

    await create_admin("owner@seed-test.brandkotha.com", "AdminTrial1234!")
    user = await db_session.scalar(
        select(User).where(User.email == "owner@seed-test.brandkotha.com")
    )
    assert user is not None
    first_id = user.id

    await create_admin("owner@seed-test.brandkotha.com", "AdminTrial1234!")
    user_again = await db_session.scalar(
        select(User).where(User.email == "owner@seed-test.brandkotha.com")
    )
    assert user_again is not None
    assert user_again.id == first_id


class _SessionProxy:
    """Lets create_admin()'s `async with AsyncSessionLocal() as db` reuse
    the test's own rolled-back-per-test session instead of opening a real
    one against the dev database."""

    def __init__(self, session):
        self._session = session

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *exc_info):
        return False
