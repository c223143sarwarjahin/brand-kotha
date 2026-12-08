"""`/pitches*` request/response shapes (A4)."""

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.application import ApplicationStatus, DeliverableStatus
from app.models.profile import PlatformEnum
from app.modules.campaigns.schemas import MatchBreakdown


class PitchCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposed_rate_bdt: int = Field(ge=0)
    pitch_message: str = Field(min_length=1)
    screening_answer: str | None = None


class DeliverableSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deliverable_url: str = Field(min_length=1, max_length=500)


class CreatorSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    display_name: str
    handle: str
    platform: PlatformEnum
    followers_count: int
    avatar_url: str | None
    is_verified: bool
    avg_rating: Decimal
    review_count: int


class PitchRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    campaign_id: uuid.UUID
    creator_id: uuid.UUID
    proposed_rate_bdt: int
    pitch_message: str
    screening_answer: str | None
    match_score: int
    match_breakdown: MatchBreakdown | None
    status: ApplicationStatus
    deliverable_url: str | None
    deliverable_status: DeliverableStatus
    accepted_at: datetime | None
    created_at: datetime

    creator: CreatorSummary | None = None
    campaign_title: str | None = None


class PitchStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ApplicationStatus


class PitchListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PitchRead]
    total: int
    page: int
    page_size: int
