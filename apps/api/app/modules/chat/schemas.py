"""`/conversations*`, `/chat/*` and the `WS /ws/chat` frame shapes (A6)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

_MAX_MESSAGE_LENGTH = 5000


class CounterpartySummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    display_name: str
    avatar_url: str | None


class ConversationRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    counterparty: CounterpartySummary
    last_message_at: datetime
    last_message_preview: str | None
    unread_count: int


class ConversationListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ConversationRead]


class MessageRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    body: str
    attachment_url: str | None
    read_at: datetime | None
    created_at: datetime


class MessageListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[MessageRead]
    total: int
    page: int
    page_size: int


class MessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=1, max_length=_MAX_MESSAGE_LENGTH)
    attachment_url: str | None = Field(default=None, max_length=500)


class WsTicketResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket: str
    expires_in_seconds: int
