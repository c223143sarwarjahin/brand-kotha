"""Proves the test harness itself: factories write real rows against
Postgres, and the per-test transaction rollback means those rows never
leak into the next test — the exact property every other module's test
suite will depend on.
"""

from sqlalchemy import select

from app.models.application import ApplicationStatus
from app.models.user import User, UserRole


async def test_user_factory_persists_within_the_test(db_session, user_factory):
    user = await user_factory(role=UserRole.CREATOR, email="isolation-a@example.com")

    found = await db_session.scalar(select(User).where(User.id == user.id))
    assert found is not None
    assert found.email == "isolation-a@example.com"


async def test_previous_test_rows_do_not_leak_across_tests(db_session):
    """Runs after the test above in the same module; if rollback isn't
    working, this row would still be visible here."""
    found = await db_session.scalar(select(User).where(User.email == "isolation-a@example.com"))
    assert found is None


async def test_full_pitch_chain_factory(
    db_session, brand_user, creator_user, campaign_factory, application_factory
):
    campaign = await campaign_factory(brand=brand_user)
    application = await application_factory(
        campaign=campaign, creator=creator_user, status=ApplicationStatus.PENDING
    )

    assert application.campaign_id == campaign.id
    assert application.creator_id == creator_user.id


async def test_creator_client_sends_an_authorization_header(creator_client, creator_user):
    response = await creator_client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert "Authorization" in creator_client.headers
    assert creator_client.headers["Authorization"].startswith("Bearer ")


async def test_second_brand_is_a_distinct_user_from_brand(brand_user, second_brand_user):
    assert brand_user.id != second_brand_user.id
    assert brand_user.role == second_brand_user.role == UserRole.BRAND
