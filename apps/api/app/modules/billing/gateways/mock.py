"""MockSandboxGateway — HMAC-signed, fully deterministic, needs zero
external accounts. Proves the billing engine (checkout, idempotency,
webhook signature verification, serializable entitlement transaction,
duplicate-webhook immunity) correct in CI, with the three real adapters
(SSLCommerz, bKash, aamarPay) landing later, off the critical path.
"""

import hashlib
import hmac
import json
from typing import Any

from app.modules.billing.gateways.base import GatewaySession, PaymentGateway, WebhookResult

_MOCK_SECRET = b"mock-sandbox-shared-secret-do-not-use-in-production"


class MockSandboxGateway:
    name = "mock_sandbox"

    async def create_session(
        self,
        *,
        amount_bdt: int,
        idempotency_key: str,
        success_url: str,
        fail_url: str,
        metadata: dict[str, Any],
    ) -> GatewaySession:
        gateway_trx_id = f"MOCK-{idempotency_key}"
        payload = {
            "gateway_trx_id": gateway_trx_id,
            "amount_bdt": amount_bdt,
            "success_url": success_url,
            "fail_url": fail_url,
            "metadata": metadata,
        }
        return GatewaySession(
            gateway_trx_id=gateway_trx_id,
            redirect_url=f"{success_url}?mock_trx_id={gateway_trx_id}",
            raw=payload,
        )

    async def verify_webhook(self, *, headers: dict[str, str], body: bytes) -> WebhookResult:
        signature = headers.get("x-mock-signature", "")
        expected = hmac.new(_MOCK_SECRET, body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return WebhookResult(
                is_valid=False, gateway_trx_id=None, status=None, amount_bdt=None, raw={}
            )

        try:
            payload = json.loads(body)
        except ValueError:
            return WebhookResult(
                is_valid=False, gateway_trx_id=None, status=None, amount_bdt=None, raw={}
            )

        return WebhookResult(
            is_valid=True,
            gateway_trx_id=payload.get("gateway_trx_id"),
            status=payload.get("status"),
            amount_bdt=payload.get("amount_bdt"),
            raw=payload,
        )

    @staticmethod
    def sign(payload: dict[str, Any]) -> tuple[bytes, str]:
        """Test/CI helper: build a webhook body + valid signature header,
        mirroring what a real gateway's server would send."""
        body = json.dumps(payload).encode()
        signature = hmac.new(_MOCK_SECRET, body, hashlib.sha256).hexdigest()
        return body, signature


def get_payment_gateway(name: str) -> PaymentGateway:
    if name == "mock_sandbox":
        return MockSandboxGateway()
    raise NotImplementedError(
        f"PaymentGateway '{name}' is owned by a teammate module and not landed yet — "
        "use 'mock_sandbox' until a real adapter is registered here."
    )
