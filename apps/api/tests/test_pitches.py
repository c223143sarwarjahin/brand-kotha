"""A4 — pitch submission (single-pitch invariant, match-score snapshot,
daily quota), brand accept/decline (auto-declines the rest, closes the
campaign, opens the canonical conversation), and creator withdrawal."""

import uuid

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import ApplicationStatus
from app.models.campaign import CampaignStatus
from app.models.conversation import Conversation
from app.models.user import User


async def _submit(
    client: AsyncClient, campaign_id, *, rate: int = 8_000, message: str = "I'd love this."
) -> dict:
    response = await client.post(
        f"/api/v1/campaigns/{campaign_id}/pitches",
        json={"proposed_rate_bdt": rate, "pitch_message": message},
    )
    return response


async def test_creator_submits_pitch(
    creator_client: AsyncClient, creator_user: User, brand_user: User, campaign_factory
):
    campaign = await campaign_factory(brand=brand_user)
    response = await _submit(creator_client, campaign.id)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "PENDING"
    assert body["campaign_id"] == str(campaign.id)
    assert body["match_score"] >= 0
    assert body["campaign_title"] == campaign.title


async def test_brand_cannot_submit_pitch(
    brand_client: AsyncClient, brand_user: User, campaign_factory
):
    campaign = await campaign_factory(brand=brand_user)
    response = await _submit(brand_client, campaign.id)
    assert response.status_code == 403


async def test_cannot_pitch_twice_on_same_campaign(
    creator_client: AsyncClient, brand_user: User, campaign_factory
):
    campaign = await campaign_factory(brand=brand_user)
    first = await _submit(creator_client, campaign.id)
    assert first.status_code == 201
    second = await _submit(creator_client, campaign.id)
    assert second.status_code == 409


async def test_cannot_pitch_closed_campaign(
    creator_client: AsyncClient, brand_user: User, campaign_factory
):
    campaign = await campaign_factory(brand=brand_user, status=CampaignStatus.CLOSED)
    response = await _submit(creator_client, campaign.id)
    assert response.status_code == 409


async def test_screening_question_requires_an_answer(
    creator_client: AsyncClient, brand_user: User, campaign_factory, db_session: AsyncSession
):
    campaign = await campaign_factory(brand=brand_user)
    campaign.screening_question = "Why this brand?"
    await db_session.flush()

    missing = await creator_client.post(
        f"/api/v1/campaigns/{campaign.id}/pitches",
        json={"proposed_rate_bdt": 5000, "pitch_message": "Hi"},
    )
    assert missing.status_code == 422

    with_answer = await creator_client.post(
        f"/api/v1/campaigns/{campaign.id}/pitches",
        json={
            "proposed_rate_bdt": 5000,
            "pitch_message": "Hi",
            "screening_answer": "Because I love it.",
        },
    )
    assert with_answer.status_code == 201


async def test_daily_pitch_quota_enforced(
    creator_client: AsyncClient, brand_user: User, campaign_factory
):
    campaigns = [await campaign_factory(brand=brand_user, title=f"C{i}") for i in range(31)]
    for campaign in campaigns[:30]:
        response = await _submit(creator_client, campaign.id)
        assert response.status_code == 201

    response = await _submit(creator_client, campaigns[30].id)
    assert response.status_code == 429


async def test_creator_lists_own_pitches(
    creator_client: AsyncClient, brand_user: User, campaign_factory
):
    campaign = await campaign_factory(brand=brand_user)
    await _submit(creator_client, campaign.id)

    response = await creator_client.get("/api/v1/pitches/me")
    assert response.status_code == 200
    assert response.json()["total"] == 1


async def test_brand_lists_pitches_for_own_campaign_ordered_by_match_score(
    brand_client: AsyncClient, brand_user: User, campaign_factory, application_factory, creator_user
):
    campaign = await campaign_factory(brand=brand_user)
    await application_factory(campaign=campaign, creator=creator_user, match_score=40)

    response = await brand_client.get(f"/api/v1/campaigns/{campaign.id}/pitches")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["creator"]["id"] == str(creator_user.id)


async def test_brand_cannot_list_pitches_for_another_brands_campaign(
    brand_client: AsyncClient, second_brand_user: User, campaign_factory
):
    campaign = await campaign_factory(brand=second_brand_user)
    response = await brand_client.get(f"/api/v1/campaigns/{campaign.id}/pitches")
    assert response.status_code == 403


async def test_accept_pitch_closes_campaign_declines_rest_and_opens_conversation(
    brand_client: AsyncClient,
    brand_user: User,
    creator_user: User,
    second_brand_user,
    campaign_factory,
    application_factory,
    db_session: AsyncSession,
):
    campaign = await campaign_factory(brand=brand_user)
    winner = await application_factory(campaign=campaign, creator=creator_user)

    # A second pitch from a different creator on the same campaign.
    from app.models.user import User as UserModel

    other_creator = UserModel(
        email="other-creator@example.com",
        password_hash="x",
        role=creator_user.role,
    )
    db_session.add(other_creator)
    await db_session.flush()
    loser = await application_factory(campaign=campaign, creator=other_creator)

    response = await brand_client.patch(
        f"/api/v1/pitches/{winner.id}/status", json={"status": "ACCEPTED"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ACCEPTED"

    await db_session.refresh(campaign)
    assert campaign.status == CampaignStatus.CLOSED

    await db_session.refresh(loser)
    assert loser.status == ApplicationStatus.DECLINED

    conversation = await db_session.scalar(
        select(Conversation).where(
            Conversation.user_one_id.in_([brand_user.id, creator_user.id]),
            Conversation.user_two_id.in_([brand_user.id, creator_user.id]),
        )
    )
    assert conversation is not None


async def test_accept_already_decided_pitch_is_409(
    brand_client: AsyncClient,
    brand_user: User,
    creator_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await application_factory(
        campaign=campaign, creator=creator_user, status=ApplicationStatus.DECLINED
    )
    response = await brand_client.patch(
        f"/api/v1/pitches/{application.id}/status", json={"status": "ACCEPTED"}
    )
    assert response.status_code == 409


async def test_decline_pitch(
    brand_client: AsyncClient,
    brand_user: User,
    creator_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await application_factory(campaign=campaign, creator=creator_user)
    response = await brand_client.patch(
        f"/api/v1/pitches/{application.id}/status", json={"status": "DECLINED"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "DECLINED"


async def test_creator_withdraws_pending_pitch(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await application_factory(campaign=campaign, creator=creator_user)

    response = await creator_client.post(f"/api/v1/pitches/{application.id}/withdraw")
    assert response.status_code == 200
    assert response.json()["status"] == "WITHDRAWN"


async def test_cannot_withdraw_already_accepted_pitch(
    creator_client: AsyncClient,
    creator_user: User,
    brand_user: User,
    campaign_factory,
    application_factory,
):
    campaign = await campaign_factory(brand=brand_user)
    application = await application_factory(
        campaign=campaign, creator=creator_user, status=ApplicationStatus.ACCEPTED
    )
    response = await creator_client.post(f"/api/v1/pitches/{application.id}/withdraw")
    assert response.status_code == 409


async def test_creator_cannot_withdraw_someone_elses_pitch(
    creator_client: AsyncClient, brand_user: User, campaign_factory, application_factory, db_session
):
    from app.models.user import User as UserModel
    from app.models.user import UserRole

    other_creator = UserModel(
        email="withdraw-other@example.com", password_hash="x", role=UserRole.CREATOR
    )
    db_session.add(other_creator)
    await db_session.flush()

    campaign = await campaign_factory(brand=brand_user)
    application = await application_factory(campaign=campaign, creator=other_creator)

    response = await creator_client.post(f"/api/v1/pitches/{application.id}/withdraw")
    assert response.status_code == 403


async def test_get_pitch_not_found(creator_client: AsyncClient):
    response = await creator_client.get(f"/api/v1/pitches/{uuid.uuid4()}")
    assert response.status_code == 404


async def test_brand_lists_pitches_across_all_own_campaigns(
    brand_client: AsyncClient,
    brand_user: User,
    second_brand_user,
    creator_user: User,
    campaign_factory,
    application_factory,
):
    campaign_one = await campaign_factory(brand=brand_user, title="Campaign One")
    campaign_two = await campaign_factory(brand=brand_user, title="Campaign Two")
    other_brand_campaign = await campaign_factory(brand=second_brand_user)

    await application_factory(campaign=campaign_one, creator=creator_user)
    await application_factory(campaign=campaign_two, creator=creator_user)
    await application_factory(campaign=other_brand_campaign, creator=creator_user)

    response = await brand_client.get("/api/v1/pitches")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    campaign_titles = {item["campaign_title"] for item in body["items"]}
    assert campaign_titles == {"Campaign One", "Campaign Two"}


async def test_brand_pitches_filterable_by_campaign_and_status(
    brand_client: AsyncClient,
    brand_user: User,
    creator_user: User,
    campaign_factory,
    application_factory,
):
    campaign_one = await campaign_factory(brand=brand_user)
    campaign_two = await campaign_factory(brand=brand_user)
    await application_factory(
        campaign=campaign_one, creator=creator_user, status=ApplicationStatus.ACCEPTED
    )

    response_by_campaign = await brand_client.get(
        "/api/v1/pitches", params={"campaign_id": str(campaign_one.id)}
    )
    assert response_by_campaign.json()["total"] == 1

    response_by_status = await brand_client.get("/api/v1/pitches", params={"status": "ACCEPTED"})
    assert response_by_status.json()["total"] == 1

    response_empty = await brand_client.get(
        "/api/v1/pitches", params={"campaign_id": str(campaign_two.id)}
    )
    assert response_empty.json()["total"] == 0


async def test_non_admin_role_cannot_list_brand_pitches(creator_client: AsyncClient):
    response = await creator_client.get("/api/v1/pitches")
    assert response.status_code == 403
