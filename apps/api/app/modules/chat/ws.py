"""`WS /ws/chat` (A6) — a 30-second single-use ticket exchanged for the
connection (WebSocket clients can't set an `Authorization` header), a
per-connection Redis Pub/Sub subscription on the user's own channel (every
device/tab a user has open receives every message addressed to them,
regardless of which conversation they're viewing), heartbeat-via-receive-
timeout, and a per-user connection cap enforced in-process.
"""

import asyncio
import json
import uuid
from dataclasses import dataclass, field

import redis.asyncio as redis
import structlog
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from redis.asyncio.client import PubSub
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import ProblemDetailException
from app.core.redis import get_redis
from app.models.user import User
from app.modules.chat import service
from app.modules.chat.schemas import MessageCreate, WsTicketResponse
from app.modules.chat.service import user_channel

logger = structlog.get_logger(__name__)

router = APIRouter(tags=["Chat"])

_TICKET_TTL_SECONDS = 30
_HEARTBEAT_TIMEOUT_SECONDS = 60
_MAX_CONNECTIONS_PER_USER = 5

# In-process connection cap — correct for the single-worker free-tier
# deployment this product targets (ADR 009); a multi-worker deployment
# would need this tracked in Redis instead, which isn't the case here.
_active_connections: dict[uuid.UUID, int] = {}


def _ticket_key(ticket: str) -> str:
    return f"ws:ticket:{ticket}"


@router.post("/chat/ws-ticket", response_model=WsTicketResponse)
async def issue_ws_ticket(
    current_user: User = Depends(get_current_user),
    redis_client: redis.Redis = Depends(get_redis),
) -> WsTicketResponse:
    ticket = uuid.uuid4().hex
    await redis_client.set(_ticket_key(ticket), str(current_user.id), ex=_TICKET_TTL_SECONDS)
    return WsTicketResponse(ticket=ticket, expires_in_seconds=_TICKET_TTL_SECONDS)


async def _resolve_ticket(redis_client: redis.Redis, ticket: str) -> uuid.UUID | None:
    try:
        raw_user_id = await redis_client.getdel(_ticket_key(ticket))
    except AttributeError:
        # Defensive fallback for a redis-py/server combination without
        # GETDEL (Redis < 6.2) — not atomic, but still single-use in
        # practice since the window between GET and DELETE is a single
        # event loop tick with nothing else touching this exact key.
        raw_user_id = await redis_client.get(_ticket_key(ticket))
        if raw_user_id is not None:
            await redis_client.delete(_ticket_key(ticket))

    if raw_user_id is None:
        return None
    return uuid.UUID(str(raw_user_id))


@dataclass(slots=True)
class _PubSubForwarder:
    websocket: WebSocket
    pubsub: PubSub
    _task: asyncio.Task | None = field(default=None, init=False)

    async def start(self) -> None:
        self._task = asyncio.create_task(self._forward())

    async def _forward(self) -> None:
        async for message in self.pubsub.listen():
            if message["type"] != "message":
                continue
            try:
                await self.websocket.send_text(message["data"])
            except Exception:  # noqa: BLE001 — socket is closing or already closed
                return

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
        await self.pubsub.aclose()


@router.websocket("/ws/chat")
async def chat_websocket(
    websocket: WebSocket,
    ticket: str,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> None:
    user_id = await _resolve_ticket(redis_client, ticket)
    if user_id is None:
        await websocket.close(code=4401, reason="Invalid or expired ticket.")
        return

    if _active_connections.get(user_id, 0) >= _MAX_CONNECTIONS_PER_USER:
        await websocket.close(code=4409, reason="Too many concurrent connections.")
        return

    user = await db.get(User, user_id)
    if user is None:
        await websocket.close(code=4401, reason="Account no longer exists.")
        return

    await websocket.accept()
    _active_connections[user_id] = _active_connections.get(user_id, 0) + 1

    pubsub = redis_client.pubsub()
    await pubsub.subscribe(user_channel(user_id))
    forwarder = _PubSubForwarder(websocket=websocket, pubsub=pubsub)
    await forwarder.start()

    try:
        while True:
            try:
                raw = await asyncio.wait_for(
                    websocket.receive_text(), timeout=_HEARTBEAT_TIMEOUT_SECONDS
                )
            except TimeoutError:
                await websocket.close(code=4408, reason="Heartbeat timeout.")
                break

            try:
                frame = json.loads(raw)
            except json.JSONDecodeError:
                continue

            frame_type = frame.get("type")
            if frame_type == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
                continue
            if frame_type != "message":
                continue

            try:
                body = MessageCreate.model_validate(frame.get("data", {}))
                conversation_id = uuid.UUID(frame["conversation_id"])
            except Exception:  # noqa: BLE001 — malformed frame, not a server error
                await websocket.send_text(
                    json.dumps({"type": "error", "detail": "Malformed message frame."})
                )
                continue

            try:
                await service.send_message(
                    db,
                    redis_client,
                    user,
                    conversation_id=conversation_id,
                    body=body.body,
                    attachment_url=body.attachment_url,
                )
            except ProblemDetailException as exc:
                await websocket.send_text(json.dumps({"type": "error", "detail": exc.detail}))
    except WebSocketDisconnect:
        pass
    finally:
        await forwarder.stop()
        _active_connections[user_id] = max(0, _active_connections.get(user_id, 1) - 1)
