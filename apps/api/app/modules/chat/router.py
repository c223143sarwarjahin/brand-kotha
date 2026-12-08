"""`/conversations*` REST endpoints (A6) — history, unread counts, and a
non-WS fallback to send a message (same `service.send_message` the WS
handler uses, so the pair guard/block check/sanitization/publish are
identical regardless of which path the client took).
"""

import uuid

import redis.asyncio as redis
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.redis import get_redis
from app.models.user import User
from app.modules.chat import service
from app.modules.chat.schemas import (
    ConversationListResponse,
    MessageCreate,
    MessageListResponse,
    MessageRead,
)

router = APIRouter(prefix="/conversations", tags=["Chat"])


@router.get("", response_model=ConversationListResponse)
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationListResponse:
    items = await service.list_my_conversations(db, current_user)
    return ConversationListResponse(items=items)


@router.get("/{conversation_id}/messages", response_model=MessageListResponse)
async def list_messages(
    conversation_id: uuid.UUID,
    page: int = 1,
    page_size: int = 50,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageListResponse:
    rows, total = await service.list_messages(
        db, current_user, conversation_id=conversation_id, page=page, page_size=page_size
    )
    return MessageListResponse(
        items=[MessageRead.model_validate(m) for m in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/{conversation_id}/read", status_code=204)
async def mark_read(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await service.mark_conversation_read(db, current_user, conversation_id=conversation_id)
    await db.commit()


@router.post("/{conversation_id}/messages", response_model=MessageRead, status_code=201)
async def send_message(
    conversation_id: uuid.UUID,
    body: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
) -> MessageRead:
    message = await service.send_message(
        db,
        redis_client,
        current_user,
        conversation_id=conversation_id,
        body=body.body,
        attachment_url=body.attachment_url,
    )
    return MessageRead.model_validate(message)
