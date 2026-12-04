"""The match-score formula, mirrored in SQL (A1/A4).

`engine.py` stays the canonical definition and the explainability source
(it's what the API returns as `match_breakdown`); this expression exists
only so `ORDER BY` can rank globally across pages — a score computed in
Python cannot do that, and TRD §10's "mirrored in SQL" was dropped in
v2.0. `tests/test_match_score_sql_parity.py` asserts the two never
disagree, across every boundary case.

One correction from the plan's illustrative SQL: the near-budget boundary
must use `FLOOR(budget * 1.2)::int`, not `(budget * 1.2)::int` —
Postgres's numeric-to-int cast *rounds* (`123.6 -> 124`), while Python's
`int()` *truncates* (`int(123.6) -> 123`). Using the rounding cast would
silently disagree with `engine.py` at specific budget values (e.g.
budget=103, rate=124: Python says over_budget/0pts, a rounding cast
would say near/12pts).
"""

from sqlalchemy import Integer, case, cast, func
from sqlalchemy.sql import ColumnElement
from sqlalchemy.sql.elements import BindParameter


def match_score_sql(
    *,
    niche_col: ColumnElement[str],
    platform_col: ColumnElement[str],
    budget_col: ColumnElement[int],
    creator_niche: str | BindParameter[str],
    creator_platform: str | BindParameter[str],
    creator_rate_bdt: int | BindParameter[int],
) -> ColumnElement[int]:
    """Returns a labeled SQL expression equal to
    `calculate_match_score(...)`'s total for the same inputs — usable
    directly in `ORDER BY` / `SELECT` against the `campaigns` table,
    ranking campaigns for one creator."""
    niche_pts = case(
        (func.lower(func.trim(niche_col)) == func.lower(func.trim(creator_niche)), 50),
        else_=0,
    )
    platform_pts = case(
        (func.upper(func.trim(platform_col)) == func.upper(func.trim(creator_platform)), 25),
        else_=0,
    )
    near_budget_ceiling = cast(func.floor(budget_col * 1.2), Integer)
    budget_pts = case(
        (creator_rate_bdt <= budget_col, 25),
        (creator_rate_bdt <= near_budget_ceiling, 12),
        else_=0,
    )
    return (niche_pts + platform_pts + budget_pts).label("match_score")
