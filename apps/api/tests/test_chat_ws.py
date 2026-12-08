"""A6 — `WS /ws/chat`: ticket issuance and single-use consumption, the
pair guard and sanitization enforced identically to the REST path,
real-time fan-out to the counterparty over Redis Pub/Sub, and the
ping/pong heartbeat frame.

Uses `httpx_ws`'s `ASGIWebSocketTransport` (not `starlette.testclient`,
which drives the ASGI app from a separate thread/event loop — fatal here,
since the per-test `AsyncSession` is a raw asyncpg connection bound to
*this* loop, and asyncpg connections cannot be used from another one).
"""

import json

import pytest
from httpx import AsyncClient
from httpx_ws import WebSocketDisconnect, WebSocketUpgradeError, aconnect_ws
from httpx_ws.transport import ASGIWebSocketTransport

from app.main import app


async def _ticket(client: AsyncClient) -> str:
    response = await client.post("/api/v1/chat/ws-ticket")
    assert response.status_code == 200
    return response.json()["ticket"]


async def _accepted_conversation_id(brand_client, creator_client):
    campaign_response = await brand_client.post(
        "/api/v1/campaigns",
        json={
            "title": "WS Setup Campaign",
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


# A fixture-scoped client (rather than one opened inline per test) hits an
# anyio cancel-scope/task mismatch on teardown under pytest-asyncio's
# function-scoped loop — httpx_ws's ASGIWebSocketTransport spawns a task
# group per connection, and its cleanup needs to happen in the exact task
# that opened it. Opening and closing the client inline in each test body
# keeps everything in one task and sidesteps that entirely.


async def test_ws_rejects_invalid_ticket():
    async with AsyncClient(transport=ASGIWebSocketTransport(app), base_url="http://test") as ws:
        with pytest.raises((WebSocketUpgradeError, WebSocketDisconnect)):
            async with aconnect_ws("/api/v1/ws/chat?ticket=not-a-real-ticket", ws):
                pass


async def test_ws_ticket_is_single_use(creator_client: AsyncClient):
    ticket = await _ticket(creator_client)

    async with AsyncClient(transport=ASGIWebSocketTransport(app), base_url="http://test") as ws:
        async with aconnect_ws(f"/api/v1/ws/chat?ticket={ticket}", ws) as session:
            await session.send_text(json.dumps({"type": "ping"}))
            assert json.loads(await session.receive_text()) == {"type": "pong"}

        with pytest.raises((WebSocketUpgradeError, WebSocketDisconnect)):
            async with aconnect_ws(f"/api/v1/ws/chat?ticket={ticket}", ws):
                pass


async def test_ws_send_message_round_trip_and_fanout(
    brand_client: AsyncClient, creator_client: AsyncClient
):
    conversation_id = await _accepted_conversation_id(brand_client, creator_client)
    creator_ticket = await _ticket(creator_client)
    brand_ticket = await _ticket(brand_client)

    async with AsyncClient(transport=ASGIWebSocketTransport(app), base_url="http://test") as ws:
        async with (
            aconnect_ws(f"/api/v1/ws/chat?ticket={creator_ticket}", ws) as creator_ws,
            aconnect_ws(f"/api/v1/ws/chat?ticket={brand_ticket}", ws) as brand_ws,
        ):
            await creator_ws.send_text(
                json.dumps(
                    {
                        "type": "message",
                        "conversation_id": conversation_id,
                        "data": {"body": "Hello from the WS!"},
                    }
                )
            )

            brand_frame = json.loads(await brand_ws.receive_text())
            assert brand_frame["type"] == "message"
            assert brand_frame["data"]["body"] == "Hello from the WS!"

            # The sender's own other connections/tabs get the echo too.
            creator_frame = json.loads(await creator_ws.receive_text())
            assert creator_frame["data"]["body"] == "Hello from the WS!"


async def test_ws_rejects_message_to_conversation_sender_is_not_party_to(
    brand_client: AsyncClient,
    creator_client: AsyncClient,
    second_brand_user,
):
    conversation_id = await _accepted_conversation_id(brand_client, creator_client)

    from app.core.security import create_access_token

    # An authenticated client for a brand outside this conversation, reusing
    # the already-overridden get_db/get_redis from the other fixtures.
    outsider_token = create_access_token(
        subject=second_brand_user.id, role=second_brand_user.role.value
    )
    async with AsyncClient(
        transport=ASGIWebSocketTransport(app),
        base_url="http://test",
        headers={"Authorization": f"Bearer {outsider_token}"},
    ) as outsider_client:
        outsider_ticket = await _ticket(outsider_client)

        async with aconnect_ws(f"/api/v1/ws/chat?ticket={outsider_ticket}", outsider_client) as ws:
            await ws.send_text(
                json.dumps(
                    {
                        "type": "message",
                        "conversation_id": conversation_id,
                        "data": {"body": "I shouldn't be able to send this."},
                    }
                )
            )
            frame = json.loads(await ws.receive_text())
            assert frame["type"] == "error"
