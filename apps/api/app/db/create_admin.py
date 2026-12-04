"""One-shot admin-creation CLI (A1, `make create-admin`).

`/auth/register` correctly refuses `ADMIN` (locked decision §4/A2), so
without this no admin can ever exist. Idempotent: re-running with the
same email updates nothing and exits cleanly rather than erroring.

Usage:
    ADMIN_EMAIL=owner@brandkotha.com ADMIN_PASSWORD='...' uv run python -m app.db.create_admin
"""

import asyncio
import os
import sys
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.audit import write_audit_log
from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User, UserRole, UserStatus


async def create_admin(email: str, password: str) -> None:
    async with AsyncSessionLocal() as db:
        existing = await db.scalar(select(User).where(User.email == email))
        if existing is not None:
            print(f"Admin '{email}' already exists (id={existing.id}) — nothing to do.")
            return

        admin = User(
            email=email,
            password_hash=get_password_hash(password),
            role=UserRole.ADMIN,
            status=UserStatus.ACTIVE,
            email_verified_at=datetime.now(UTC),
        )
        db.add(admin)
        await db.flush()

        await write_audit_log(
            db,
            actor_id=admin.id,
            action="admin.bootstrap_created",
            entity_type="user",
            entity_id=admin.id,
            diff={"role": "ADMIN", "email": email},
        )
        await db.commit()
        print(f"Created admin '{email}' (id={admin.id}).")


def main() -> None:
    email = os.environ.get("ADMIN_EMAIL")
    password = os.environ.get("ADMIN_PASSWORD")
    if not email or not password:
        print(
            "Set ADMIN_EMAIL and ADMIN_PASSWORD environment variables before running this.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    asyncio.run(create_admin(email, password))


if __name__ == "__main__":
    main()
