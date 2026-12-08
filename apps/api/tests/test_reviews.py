"""A5 — deliverable happy path (submit → approve) and review eligibility
(ADR 005: an `APPROVED` deliverable, or a 7-day fallback from
`accepted_at`), one-per-side enforcement, and aggregate recompute."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import ApplicationStatus, DeliverableStatus
from app.models.brand_profile import BrandProfile
from app.models.user import User


async def _accepted_application(application_factory, *, campaign, creator):
    return await application_factory(
        campaign=campaign, creator=creator, status=ApplicationStatus.ACCEPTED
    )


async def test_creator_submits_deliverable(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )

    response = await creator_client.post(
        f"/api/v1/pitches/{application.id}/deliverable",
        json={"deliverable_url": "https://example.com/final-reel.mp4"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["deliverable_status"] == "SUBMITTED"
    assert body["deliverable_url"] == "https://example.com/final-reel.mp4"


async def test_cannot_submit_deliverable_before_acceptance(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await application_factory(campaign=campaign, creator=creator_user)  # PENDING

    response = await creator_client.post(
        f"/api/v1/pitches/{application.id}/deliverable",
        json={"deliverable_url": "https://example.com/x.mp4"},
    )
    assert response.status_code == 409


async def test_brand_approves_submitted_deliverable(
    brand_client: AsyncClient,
    brand_user: User,
    creator_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.deliverable_status = DeliverableStatus.SUBMITTED

    response = await brand_client.post(f"/api/v1/pitches/{application.id}/deliverable/approve")
    assert response.status_code == 200
    assert response.json()["deliverable_status"] == "APPROVED"


async def test_cannot_approve_unsubmitted_deliverable(
    brand_client: AsyncClient,
    brand_user: User,
    creator_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )

    response = await brand_client.post(f"/api/v1/pitches/{application.id}/deliverable/approve")
    assert response.status_code == 409


async def test_review_blocked_before_approval_or_fallback_window(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )

    response = await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews", json={"stars": 5, "comment": "Great!"}
    )
    assert response.status_code == 409


async def test_review_allowed_after_deliverable_approved(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.deliverable_status = DeliverableStatus.APPROVED
    await db_session.flush()

    response = await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews",
        json={"stars": 5, "comment": "Fantastic brand to work with."},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["to_user_id"] == str(brand_user.id)
    assert body["from_user_id"] == str(creator_user.id)


async def test_review_allowed_via_seven_day_fallback(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.accepted_at = datetime.now(UTC) - timedelta(days=8)
    await db_session.flush()

    response = await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews", json={"stars": 4, "comment": "All good."}
    )
    assert response.status_code == 201


async def test_review_not_yet_eligible_within_seven_days_without_approval(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.accepted_at = datetime.now(UTC) - timedelta(days=3)
    await db_session.flush()

    response = await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews", json={"stars": 4, "comment": "Too soon."}
    )
    assert response.status_code == 409


async def test_public_featured_reviews_require_no_auth(
    client: AsyncClient,
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.deliverable_status = DeliverableStatus.APPROVED
    await db_session.flush()
    await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews",
        json={"stars": 5, "comment": "Fantastic brand to work with, paid on time."},
    )

    response = await client.get("/api/v1/reviews/public/featured")

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["stars"] == 5
    assert "from_user_id" not in body["items"][0]
    assert body["items"][0]["reviewer_role"] == "CREATOR"


async def test_public_featured_reviews_excludes_short_comments(
    client: AsyncClient,
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.deliverable_status = DeliverableStatus.APPROVED
    await db_session.flush()
    await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews", json={"stars": 5, "comment": "Good."}
    )

    response = await client.get("/api/v1/reviews/public/featured")

    assert response.json()["items"] == []


async def test_cannot_review_twice_for_same_side(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.deliverable_status = DeliverableStatus.APPROVED
    await db_session.flush()

    first = await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews", json={"stars": 5, "comment": "Love it."}
    )
    assert first.status_code == 201
    second = await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews", json={"stars": 1, "comment": "Again."}
    )
    assert second.status_code == 409


async def test_both_sides_can_review_independently(
    creator_client: AsyncClient,
    brand_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.deliverable_status = DeliverableStatus.APPROVED
    await db_session.flush()

    creator_side = await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews",
        json={"stars": 5, "comment": "Brand was great."},
    )
    brand_side = await brand_client.post(
        f"/api/v1/pitches/{application.id}/reviews",
        json={"stars": 4, "comment": "Creator delivered."},
    )
    assert creator_side.status_code == 201
    assert brand_side.status_code == 201


async def test_review_recomputes_recipient_aggregate(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.deliverable_status = DeliverableStatus.APPROVED
    await db_session.flush()

    await creator_client.post(
        f"/api/v1/pitches/{application.id}/reviews", json={"stars": 4, "comment": "Solid."}
    )

    brand_profile = await db_session.get(BrandProfile, brand_user.id)
    await db_session.refresh(brand_profile)
    assert brand_profile.review_count == 1
    assert float(brand_profile.avg_rating) == 4.0


async def test_non_party_cannot_review(
    brand_client: AsyncClient,
    second_brand_user,
    creator_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=second_brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )

    response = await brand_client.post(
        f"/api/v1/pitches/{application.id}/reviews",
        json={"stars": 3, "comment": "Not mine to review."},
    )
    assert response.status_code == 403


async def test_list_my_reviews(
    brand_client: AsyncClient,
    brand_user: User,
    creator_user: User,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await _accepted_application(
        application_factory, campaign=campaign, creator=creator_user
    )
    application.deliverable_status = DeliverableStatus.APPROVED
    await db_session.flush()

    from app.models.review import Review

    db_session.add(
        Review(
            application_id=application.id,
            from_user_id=creator_user.id,
            to_user_id=brand_user.id,
            stars=5,
            comment="Great brand",
        )
    )
    await db_session.flush()

    response = await brand_client.get("/api/v1/reviews/me")
    assert response.status_code == 200
    assert response.json()["total"] == 1
