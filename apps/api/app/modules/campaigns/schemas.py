"""`/campaigns*` request/response shapes (A4)."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.application import ApplicationStatus
from app.models.campaign import CampaignStatus, CampaignType
from app.models.profile import PlatformEnum


class CampaignCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=180)
    category: str = Field(min_length=1, max_length=60)
    platform: PlatformEnum
    budget_bdt: int = Field(ge=0)
    deliverables: list[str] = Field(min_length=1)
    campaign_type: CampaignType = CampaignType.PAID_PROMO
    deadline: date | None = None
    content_format: str | None = Field(default=None, max_length=60)
    objective: str | None = None
    dos: list[str] | None = None
    donts: list[str] | None = None
    reference_links: list[str] | None = None
    screening_question: str | None = None


class CampaignUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=180)
    category: str | None = Field(default=None, min_length=1, max_length=60)
    platform: PlatformEnum | None = None
    budget_bdt: int | None = Field(default=None, ge=0)
    deliverables: list[str] | None = Field(default=None, min_length=1)
    campaign_type: CampaignType | None = None
    status: CampaignStatus | None = None
    deadline: date | None = None
    content_format: str | None = Field(default=None, max_length=60)
    objective: str | None = None
    dos: list[str] | None = None
    donts: list[str] | None = None
    reference_links: list[str] | None = None
    screening_question: str | None = None


class MatchBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")

    niche_match: bool
    platform_match: bool
    budget_fit: str
    breakdown: dict[str, int]


class CampaignRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    brand_id: uuid.UUID
    brand_name: str | None = None
    title: str
    category: str
    platform: PlatformEnum
    budget_bdt: int
    deliverables: list[str]
    campaign_type: CampaignType
    status: CampaignStatus
    featured_until: datetime | None
    deadline: date | None
    content_format: str | None
    objective: str | None
    dos: list[str] | None
    donts: list[str] | None
    reference_links: list[str] | None
    screening_question: str | None
    created_at: datetime

    match_score: int | None = None
    match_breakdown: MatchBreakdown | None = None
    my_application_id: uuid.UUID | None = None
    my_application_status: ApplicationStatus | None = None


class CampaignListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[CampaignRead]
    total: int
    page: int
    page_size: int


class PublicCampaignTeaser(BaseModel):
    """Unauthenticated landing-page teaser — deliberately excludes
    `brand_id`, briefing fields (`dos`/`donts`/`screening_question`/
    `reference_links`) and anything else not meant for a logged-out
    visitor."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    title: str
    brand_name: str | None
    category: str
    platform: PlatformEnum
    budget_bdt: int
    deliverables_count: int


class PublicCampaignTeaserListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PublicCampaignTeaser]
    total_open: int
