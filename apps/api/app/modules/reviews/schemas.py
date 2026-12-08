"""`/reviews*` request/response shapes (A5)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stars: int = Field(ge=1, le=5)
    comment: str = Field(min_length=1)


class ReviewRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    from_user_id: uuid.UUID
    to_user_id: uuid.UUID
    stars: int
    comment: str
    created_at: datetime


class ReviewListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ReviewRead]
    total: int
    page: int
    page_size: int


class PublicReviewTeaser(BaseModel):
    """Unauthenticated landing-page testimonial — just enough to read as a
    real quote (reviewer's display name + role, stars, comment), never the
    underlying user/application/email identifiers."""

    model_config = ConfigDict(extra="forbid")

    stars: int
    comment: str
    reviewer_name: str
    reviewer_role: str


class PublicReviewTeaserListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PublicReviewTeaser]
