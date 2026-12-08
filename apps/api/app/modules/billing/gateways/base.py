"""PaymentGateway protocol (A0/A7) — Akash implements SSLCommerzGateway and
AamarPayGateway, Rawfun implements BkashTokenizedGateway, behind this
interface. A7's checkout/webhook flow is proven correct against
MockSandboxGateway before a single real gateway credential exists.
"""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class GatewaySession:
    """What `create_session` hands back to the checkout endpoint."""

    gateway_trx_id: str
    redirect_url: str
    raw: dict[str, Any]


@dataclass(frozen=True, slots=True)
class WebhookResult:
    """What `verify_webhook` hands back to the webhook handler. `is_valid`
    gates the 401; everything else lets the handler stay gateway-agnostic."""

    is_valid: bool
    gateway_trx_id: str | None
    status: str | None  # "CONFIRMED" | "FAILED" — gateway-neutral
    amount_bdt: int | None
    raw: dict[str, Any]


class PaymentGateway(Protocol):
    name: str

    async def create_session(
        self,
        *,
        amount_bdt: int,
        idempotency_key: str,
        success_url: str,
        fail_url: str,
        metadata: dict[str, Any],
    ) -> GatewaySession:
        """Start a checkout session. Must never trust a client-supplied
        price — callers always pass the server-computed amount."""
        ...

    async def verify_webhook(
        self,
        *,
        headers: dict[str, str],
        body: bytes,
    ) -> WebhookResult:
        """Verify the webhook signature and normalize its payload. Must
        return is_valid=False rather than raise on a bad signature, so the
        handler can 401 uniformly across gateways."""
        ...
