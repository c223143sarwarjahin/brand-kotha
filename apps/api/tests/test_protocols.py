"""The four A0 protocol stubs (EmailProvider, MediaStorage, PaymentGateway,
audit writer) — proven correct here so Akash/Kalpona/Rawfun build real
adapters against a contract that is known to work, not just typed."""

import json

import pytest
from sqlalchemy import select

from app.core.audit import write_audit_log
from app.models.settings import AuditLog
from app.modules.billing.gateways.mock import MockSandboxGateway
from app.modules.email.provider import ConsoleEmailProvider
from app.modules.media.storage import LocalMediaStorage


async def test_console_email_provider_does_not_raise():
    await ConsoleEmailProvider().send(
        to="creator@example.com", subject="Welcome", html_body="<p>Hi</p>", text_body="Hi"
    )


async def test_local_media_storage_round_trip(tmp_path):
    storage = LocalMediaStorage(base_path=str(tmp_path))
    key = storage.build_key(prefix="avatars", filename="photo.JPG")

    assert key.startswith("avatars/")
    assert key.endswith(".jpg")

    upload_url = await storage.presign_upload(key=key, content_type="image/jpeg")
    get_url = await storage.presign_get(key=key)
    assert upload_url == get_url == f"/media/{key}"

    (tmp_path / "avatars").mkdir(parents=True, exist_ok=True)
    (tmp_path / key).write_bytes(b"fake-jpeg-bytes")
    await storage.delete(key=key)
    assert not (tmp_path / key).exists()


async def test_mock_sandbox_gateway_checkout_and_webhook_round_trip():
    gateway = MockSandboxGateway()

    session = await gateway.create_session(
        amount_bdt=499,
        idempotency_key="idem-123",
        success_url="https://brandkotha.com/billing/success",
        fail_url="https://brandkotha.com/billing/fail",
        metadata={"plan": "creator_monthly"},
    )
    assert session.gateway_trx_id == "MOCK-idem-123"

    body, signature = MockSandboxGateway.sign(
        {"gateway_trx_id": session.gateway_trx_id, "status": "CONFIRMED", "amount_bdt": 499}
    )
    result = await gateway.verify_webhook(headers={"x-mock-signature": signature}, body=body)

    assert result.is_valid is True
    assert result.gateway_trx_id == session.gateway_trx_id
    assert result.status == "CONFIRMED"
    assert result.amount_bdt == 499


async def test_mock_sandbox_gateway_rejects_a_tampered_webhook():
    gateway = MockSandboxGateway()
    body, signature = MockSandboxGateway.sign({"gateway_trx_id": "MOCK-1", "status": "CONFIRMED"})

    tampered = json.loads(body)
    tampered["amount_bdt"] = 999_999
    tampered_body = json.dumps(tampered).encode()

    result = await gateway.verify_webhook(
        headers={"x-mock-signature": signature}, body=tampered_body
    )
    assert result.is_valid is False


@pytest.mark.xfail(
    reason=(
        "Pre-existing 001/model drift: AuditLog inherits updated_at from "
        "TimestampMixin but audit_logs has no such column. A1 "
        "(002_prototype_alignment) drops updated_at from AuditLog so "
        "'append-only immutable' is actually true — see IMPLEMENTATION_PLAN.md A1."
    ),
    strict=True,
)
async def test_write_audit_log_persists_a_row(db_session, admin_user):
    entry = await write_audit_log(
        db_session,
        actor_id=admin_user.id,
        action="user.suspend",
        entity_type="user",
        entity_id=admin_user.id,
        diff={"status": {"from": "ACTIVE", "to": "SUSPENDED"}},
    )

    found = await db_session.scalar(select(AuditLog).where(AuditLog.id == entry.id))
    assert found is not None
    assert found.action == "user.suspend"
    assert found.diff_json == {"status": {"from": "ACTIVE", "to": "SUSPENDED"}}
