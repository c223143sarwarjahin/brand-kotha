"""Parity fixtures (A1 exit gate): the SQL match-score expression used for
`ORDER BY` must never disagree with `engine.py`'s Python calculation —
across every boundary case, not just the happy path. A rounding-vs-
truncation mismatch here would silently mis-rank "best matches," the
product's core differentiator (PRD §2.2).
"""

import pytest
from sqlalchemy import literal, select

from app.modules.matching.engine import calculate_match_score
from app.modules.matching.sql_expression import match_score_sql

BOUNDARY_CASES = [
    # (creator_niche, creator_platform, creator_rate_bdt,
    #  campaign_category, campaign_platform, campaign_budget_bdt)
    ("Beauty", "INSTAGRAM", 10_000, "Beauty", "INSTAGRAM", 12_000),  # exact everything
    ("Beauty", "INSTAGRAM", 10_000, "Beauty", "INSTAGRAM", 10_000),  # rate == budget boundary
    ("Tech", "YOUTUBE", 11_000, "Tech", "YOUTUBE", 10_000),  # near budget (within 20%)
    ("Fashion", "FACEBOOK", 5_000, "Fitness", "FACEBOOK", 5_000),  # niche mismatch
    ("Food", "TIKTOK", 20_000, "Food", "TIKTOK", 10_000),  # over budget
    ("Beauty", "INSTAGRAM", 5_000, "Beauty", "FACEBOOK", 5_000),  # platform mismatch
    (" Beauty ", "instagram", 10_000, "beauty", " INSTAGRAM ", 10_000),  # whitespace/case
    # rounding-vs-truncation boundary: floor(103*1.2) = 123 (Python int() truncates);
    # a naive Postgres (:budget*1.2)::int cast would round 123.6 -> 124 instead.
    ("Tech", "YOUTUBE", 123, "Tech", "YOUTUBE", 103),  # at the true floor boundary -> near
    ("Tech", "YOUTUBE", 124, "Tech", "YOUTUBE", 103),  # one above it -> over_budget
    ("Beauty", "INSTAGRAM", 0, "Beauty", "INSTAGRAM", 0),  # zero budget, zero rate -> exact
    ("Beauty", "INSTAGRAM", 1, "Beauty", "INSTAGRAM", 0),  # zero budget, nonzero rate -> over
]


@pytest.mark.parametrize(
    "creator_niche,creator_platform,creator_rate_bdt,campaign_category,campaign_platform,campaign_budget_bdt",
    BOUNDARY_CASES,
)
async def test_sql_expression_matches_python_engine(
    db_session,
    creator_niche,
    creator_platform,
    creator_rate_bdt,
    campaign_category,
    campaign_platform,
    campaign_budget_bdt,
):
    expected_score, _ = calculate_match_score(
        creator_niche=creator_niche,
        creator_platform=creator_platform,
        creator_rate_bdt=creator_rate_bdt,
        campaign_category=campaign_category,
        campaign_platform=campaign_platform,
        campaign_budget_bdt=campaign_budget_bdt,
    )

    expr = match_score_sql(
        niche_col=literal(campaign_category),
        platform_col=literal(campaign_platform),
        budget_col=literal(campaign_budget_bdt),
        creator_niche=creator_niche,
        creator_platform=creator_platform,
        creator_rate_bdt=creator_rate_bdt,
    )
    sql_score = await db_session.scalar(select(expr))

    assert sql_score == expected_score, (
        f"SQL/Python disagree for niche={creator_niche!r} platform={creator_platform!r} "
        f"rate={creator_rate_bdt} vs category={campaign_category!r} "
        f"platform={campaign_platform!r} budget={campaign_budget_bdt}: "
        f"sql={sql_score} python={expected_score}"
    )
