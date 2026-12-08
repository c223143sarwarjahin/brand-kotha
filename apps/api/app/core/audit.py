"""Audit-row writer (A0) — called from every admin mutation. Rawfun builds
the viewer (filtering, cursor pagination, CSV export) on top of this
table; until that ships, rows are written from day one and are readable
directly from the database (see WORK_ALLOCATION.md).
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.settings import AuditLog


async def write_audit_log(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    diff: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Appends one immutable audit row. Callers run this inside the same
    transaction as the mutation it describes — never fire-and-forget —
    so an admin action and its audit trail commit or roll back together."""
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        diff_json=diff,
        ip_address=ip_address,
    )
    db.add(entry)
    await db.flush()
    return entry
