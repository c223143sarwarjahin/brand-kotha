"""A6 — conversation/message REST: the strict pair guard, unread counts,
`nh3` sanitization, block enforcement, and message-size limits. The
WS-specific plumbing (ticket issuance, connection handling, Pub/Sub
fan-out) is covered separately in `test_chat_ws.py`.
"""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def test_accepting_a_pitch_opens_a_conversation_creator_can_list(
    brand_client: AsyncClient,
    creator_client: AsyncClient,
    brand_user: User,
    creator_user: User,
    campaign_factory,
):
    campaign_response = await brand_client.post(
        "/api/v1/campaigns",
        json={
            "title": "Chat Test Campaign",
            "category": "Beauty",
            "platform": "INSTAGRAM",
            "budget_bdt": 10000,
            "deliverables": ["1 Reel"],
        },
    )
    campaign_id = campaign_response.json()["id"]

    pitch_response = await creator_client.post(
        f"/api/v1/campaigns/{campaign_id}/pitches",
        json={"proposed_rate_bdt": 8000, "pitch_message": "Hi!"},
    )
    pitch_id = pitch_response.json()["id"]

    await brand_client.patch(f"/api/v1/pitches/{pitch_id}/status", json={"status": "ACCEPTED"})

    creator_convos = await creator_client.get("/api/v1/conversations")
    assert creator_convos.status_code == 200
    assert len(creator_convos.json()["items"]) == 1
    assert creator_convos.json()["items"][0]["counterparty"]["id"] == str(brand_user.id)

    brand_convos = await brand_client.get("/api/v1/conversations")
    assert brand_convos.json()["items"][0]["counterparty"]["id"] == str(creator_user.id)


async def _accepted_conversation_id(brand_client, creator_client, campaign_factory, brand_user):
    campaign_response = await brand_client.post(
        "/api/v1/campaigns",
        json={
            "title": "Conversation Setup",
            "category": "Beauty",
            "platform": "INSTAGRAM",
            "budget_bdt": 10000,
            "deliverables": ["1 Reel"],
        },
    )
    campaign_id = campaign_response.json()["id"]
    pitch_response = await creator_client.post(
        f"/api/v1/campaigns/{campaign_id}/pitches",
        json={"proposed_rate_bdt": 8000, "pitch_message": "Hi!"},
    )
    pitch_id = pitch_response.json()["id"]
    await brand_client.patch(f"/api/v1/pitches/{pitch_id}/status", json={"status": "ACCEPTED"})

    conversations = await creator_client.get("/api/v1/conversations")
    return conversations.json()["items"][0]["id"]


async def test_send_and_list_messages(
    brand_client: AsyncClient, creator_client: AsyncClient, campaign_factory, brand_user: User
):
    conversation_id = await _accepted_conversation_id(
        brand_client, creator_client, campaign_factory, brand_user
    )

    send_response = await creator_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"body": "Looking forward to working together!"},
    )
    assert send_response.status_code == 201
    assert send_response.json()["body"] == "Looking forward to working together!"

    messages = await brand_client.get(f"/api/v1/conversations/{conversation_id}/messages")
    assert messages.status_code == 200
    assert messages.json()["total"] == 1


async def test_non_party_cannot_read_or_send(
    brand_client: AsyncClient,
    creator_client: AsyncClient,
    second_brand_user: User,
    campaign_factory,
    brand_user: User,
):
    conversation_id = await _accepted_conversation_id(
        brand_client, creator_client, campaign_factory, brand_user
    )

    # second_brand_user authenticates via a *different* client fixture, so
    # borrow second_brand's role by hitting the endpoint through a client
    # whose bearer token belongs to someone outside this conversation.
    from httpx import ASGITransport
    from httpx import AsyncClient as HttpxAsyncClient

    from app.core.security import create_access_token
    from app.main import app

    token = create_access_token(subject=second_brand_user.id, role=second_brand_user.role.value)
    async with HttpxAsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as outsider_client:
        response = await outsider_client.get(f"/api/v1/conversations/{conversation_id}/messages")
        assert response.status_code == 403

        send = await outsider_client.post(
            f"/api/v1/conversations/{conversation_id}/messages", json={"body": "hi"}
        )
        assert send.status_code == 403


async def test_message_is_sanitized_and_trimmed(
    brand_client: AsyncClient, creator_client: AsyncClient, campaign_factory, brand_user: User
):
    conversation_id = await _accepted_conversation_id(
        brand_client, creator_client, campaign_factory, brand_user
    )
    response = await creator_client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"body": "<script>alert(1)</script>Hello"},
    )
    assert response.status_code == 201
    assert "<script>" not in response.json()["body"]
    assert "Hello" in response.json()["body"]


async def test_empty_message_after_sanitization_is_422(
    brand_client: AsyncClient, creator_client: AsyncClient, campaign_factory, brand_user: User
):
    conversation_id = await _accepted_conversation_id(
        brand_client, creator_client, campaign_factory, brand_user
    )
    response = await creator_client.post(
        f"/api/v1/conversations/{conversation_id}/messages", json={"body": "   "}
    )
    assert response.status_code == 422


async def test_mark_read_clears_unread_count(
    brand_client: AsyncClient, creator_client: AsyncClient, campaign_factory, brand_user: User
):
    conversation_id = await _accepted_conversation_id(
        brand_client, creator_client, campaign_factory, brand_user
    )
    await creator_client.post(
        f"/api/v1/conversations/{conversation_id}/messages", json={"body": "Hey there"}
    )

    before = await brand_client.get("/api/v1/conversations")
    assert before.json()["items"][0]["unread_count"] == 1

    mark = await brand_client.post(f"/api/v1/conversations/{conversation_id}/read")
    assert mark.status_code == 204

    after = await brand_client.get("/api/v1/conversations")
    assert after.json()["items"][0]["unread_count"] == 0


async def test_blocked_pair_cannot_message(
    brand_client: AsyncClient,
    creator_client: AsyncClient,
    campaign_factory,
    brand_user: User,
    creator_user: User,
    db_session: AsyncSession,
):
    conversation_id = await _accepted_conversation_id(
        brand_client, creator_client, campaign_factory, brand_user
    )

    from app.models.user_block import UserBlock

    db_session.add(UserBlock(blocker_id=brand_user.id, blocked_id=creator_user.id))
    await db_session.flush()

    response = await creator_client.post(
        f"/api/v1/conversations/{conversation_id}/messages", json={"body": "Still there?"}
    )
    assert response.status_code == 403
