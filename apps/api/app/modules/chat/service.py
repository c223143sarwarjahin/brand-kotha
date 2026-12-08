"""`/conversations*` and chat business logic (A6) — the strict pair guard,
block enforcement (`user_blocks` is Akash's `moderation` table; A6 reads
it at both the REST and WS boundary per `WORK_ALLOCATION.md`), `nh3`
sanitization, and persist-before-publish so a dropped Redis publish never
loses a message that the database already has.
"""

import json
import uuid
from datetime import UTC, datetime

import nh3
import redis.asyncio as redis
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProblemDetailException
from app.models.brand_profile import BrandProfile
from app.models.conversation import Conversation, Message
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.models.user_block import UserBlock
from app.modules.chat.schemas import ConversationRead, CounterpartySummary, MessageRead

_MAX_MESSAGE_LENGTH = 5000


def user_channel(user_id: uuid.UUID) -> str:
    return f"chat:user:{user_id}"


async def _counterparty_summary(db: AsyncSession, user_id: uuid.UUID) -> CounterpartySummary:
    user = await db.get(User, user_id)
    if user is None:
        return CounterpartySummary(id=user_id, display_name="Deleted user", avatar_url=None)

    if user.role == UserRole.CREATOR:
        profile = await db.get(Profile, user_id)
        return CounterpartySummary(
            id=user_id,
            display_name=profile.display_name if profile else user.email,
            avatar_url=profile.avatar_url if profile else None,
        )

    brand_profile = await db.get(BrandProfile, user_id)
    return CounterpartySummary(
        id=user_id,
        display_name=brand_profile.brand_name if brand_profile else user.email,
        avatar_url=brand_profile.logo_url if brand_profile else None,
    )


async def is_blocked_pair(db: AsyncSession, user_a_id: uuid.UUID, user_b_id: uuid.UUID) -> bool:
    existing = await db.scalar(
        select(UserBlock.id).where(
            or_(
                (UserBlock.blocker_id == user_a_id) & (UserBlock.blocked_id == user_b_id),
                (UserBlock.blocker_id == user_b_id) & (UserBlock.blocked_id == user_a_id),
            )
        )
    )
    return existing is not None


async def _get_conversation_for_party(
    db: AsyncSession, user: User, *, conversation_id: uuid.UUID
) -> Conversation:
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None:
        raise ProblemDetailException(
            status_code=404, title="Not Found", detail="Conversation not found."
        )
    if user.id not in (conversation.user_one_id, conversation.user_two_id):
        raise ProblemDetailException(
            status_code=403, title="Forbidden", detail="You are not a party to this conversation."
        )
    return conversation


def _counterparty_id(conversation: Conversation, user_id: uuid.UUID) -> uuid.UUID:
    return (
        conversation.user_two_id
        if conversation.user_one_id == user_id
        else conversation.user_one_id
    )


async def list_my_conversations(db: AsyncSession, user: User) -> list[ConversationRead]:
    rows = await db.scalars(
        select(Conversation)
        .where(or_(Conversation.user_one_id == user.id, Conversation.user_two_id == user.id))
        .order_by(Conversation.last_message_at.desc())
    )
    conversations = list(rows.all())

    items: list[ConversationRead] = []
    for conversation in conversations:
        counterparty_id = _counterparty_id(conversation, user.id)
        unread_count = await db.scalar(
            select(func.count()).where(
                Message.conversation_id == conversation.id,
                Message.sender_id == counterparty_id,
                Message.read_at.is_(None),
            )
        )
        last_message = await db.scalar(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.created_at.desc())
            .limit(1)
        )
        items.append(
            ConversationRead(
                id=conversation.id,
                counterparty=await _counterparty_summary(db, counterparty_id),
                last_message_at=conversation.last_message_at,
                last_message_preview=last_message.body[:200] if last_message else None,
                unread_count=unread_count or 0,
            )
        )
    return items


async def list_messages(
    db: AsyncSession, user: User, *, conversation_id: uuid.UUID, page: int, page_size: int
) -> tuple[list[Message], int]:
    await _get_conversation_for_party(db, user, conversation_id=conversation_id)

    base = select(Message).where(Message.conversation_id == conversation_id)
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = await db.scalars(
        base.order_by(Message.created_at.asc()).offset((page - 1) * page_size).limit(page_size)
    )
    return list(rows.all()), total


async def mark_conversation_read(
    db: AsyncSession, user: User, *, conversation_id: uuid.UUID
) -> None:
    conversation = await _get_conversation_for_party(db, user, conversation_id=conversation_id)
    counterparty_id = _counterparty_id(conversation, user.id)

    unread = await db.scalars(
        select(Message).where(
            Message.conversation_id == conversation.id,
            Message.sender_id == counterparty_id,
            Message.read_at.is_(None),
        )
    )
    now = datetime.now(UTC)
    for message in unread:
        message.read_at = now
    await db.flush()


async def send_message(
    db: AsyncSession,
    redis_client: redis.Redis,
    sender: User,
    *,
    conversation_id: uuid.UUID,
    body: str,
    attachment_url: str | None,
) -> Message:
    conversation = await _get_conversation_for_party(db, sender, conversation_id=conversation_id)
    counterparty_id = _counterparty_id(conversation, sender.id)

    if await is_blocked_pair(db, sender.id, counterparty_id):
        raise ProblemDetailException(
            status_code=403,
            title="Forbidden",
            detail="You cannot message this user.",
        )

    clean_body = nh3.clean(body).strip()
    if not clean_body:
        raise ProblemDetailException(
            status_code=422, title="Validation Error", detail="Message body cannot be empty."
        )
    if len(clean_body) > _MAX_MESSAGE_LENGTH:
        raise ProblemDetailException(
            status_code=422,
            title="Validation Error",
            detail=f"Message body exceeds {_MAX_MESSAGE_LENGTH} characters.",
        )

    message = Message(
        conversation_id=conversation.id,
        sender_id=sender.id,
        body=clean_body,
        attachment_url=attachment_url,
    )
    db.add(message)
    conversation.last_message_at = datetime.now(UTC)
    await db.flush()
    await db.commit()

    payload = MessageRead.model_validate(message).model_dump(mode="json")
    event = json.dumps({"type": "message", "data": payload})
    # Persist-before-publish: the row above is already committed, so a
    # dropped or failed publish loses only the real-time nudge, never the
    # message itself — the recipient still sees it on next poll/reconnect.
    try:
        await redis_client.publish(user_channel(sender.id), event)
        await redis_client.publish(user_channel(counterparty_id), event)
    except redis.RedisError:
        pass

    return message
