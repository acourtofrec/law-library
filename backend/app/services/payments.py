"""Payment adapter. PAYMENT_PROVIDER = stub | stripe (processor chosen before launch).

The stub never charges anyone. Outside production it offers a confirm step so
the whole purchase flow can be tested end to end.
"""
import hashlib
import hmac
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.core.config import get_settings


@dataclass
class CheckoutResult:
    provider_ref: str
    redirect_url: str | None


@dataclass
class PaymentEvent:
    kind: str                 # paid, canceled, failed
    provider_ref: str
    amount_cents: int | None = None
    period_end_epoch: int | None = None


class PaymentProvider(ABC):
    name: str

    @abstractmethod
    async def create_checkout(self, *, ref: str, tier_code: str, amount_cents: int, recurring: bool,
                              email: str, success_url: str, cancel_url: str) -> CheckoutResult: ...

    @abstractmethod
    def parse_webhook(self, body: bytes, headers: dict) -> list[PaymentEvent]: ...

    @abstractmethod
    async def cancel(self, provider_ref: str) -> None: ...


class StubProvider(PaymentProvider):
    name = "stub"

    async def create_checkout(self, *, ref, tier_code, amount_cents, recurring, email, success_url, cancel_url):
        return CheckoutResult(provider_ref=f"stub_{ref}", redirect_url=None)

    def parse_webhook(self, body, headers):
        return []

    async def cancel(self, provider_ref):
        return None


class StripeProvider(PaymentProvider):
    """Stripe Checkout over its REST API (no SDK). Prices are sent inline from our tier_prices."""
    name = "stripe"

    async def create_checkout(self, *, ref, tier_code, amount_cents, recurring, email, success_url, cancel_url):
        s = get_settings()
        data = {
            "mode": "subscription" if recurring else "payment",
            "success_url": success_url,
            "cancel_url": cancel_url,
            "customer_email": email,
            "client_reference_id": ref,
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][price_data][unit_amount]": str(amount_cents),
            "line_items[0][price_data][product_data][name]": tier_code,
            "metadata[ref]": ref,
        }
        if recurring:
            data["line_items[0][price_data][recurring][interval]"] = "month"
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post("https://api.stripe.com/v1/checkout/sessions", data=data,
                             auth=(s.stripe_secret_key, ""))
            r.raise_for_status()
            j = r.json()
        return CheckoutResult(provider_ref=j["id"], redirect_url=j["url"])

    def parse_webhook(self, body, headers):
        s = get_settings()
        sig = headers.get("stripe-signature", "")
        parts = dict(p.split("=", 1) for p in sig.split(",") if "=" in p)
        expected = hmac.new(s.stripe_webhook_secret.encode(), f"{parts.get('t')}.".encode() + body,
                            hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, parts.get("v1", "")) or abs(time.time() - int(parts.get("t", 0))) > 300:
            raise ValueError("bad signature")
        import json
        evt = json.loads(body)
        obj = evt["data"]["object"]
        if evt["type"] == "checkout.session.completed":
            return [PaymentEvent("paid", obj["id"], obj.get("amount_total"))]
        if evt["type"] in ("customer.subscription.deleted",):
            return [PaymentEvent("canceled", obj["id"])]
        return []

    async def cancel(self, provider_ref):
        s = get_settings()
        if not provider_ref.startswith("sub_"):
            return
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post(f"https://api.stripe.com/v1/subscriptions/{provider_ref}",
                             data={"cancel_at_period_end": "true"}, auth=(s.stripe_secret_key, ""))
            r.raise_for_status()


def get_provider() -> PaymentProvider:
    return StripeProvider() if get_settings().payment_provider == "stripe" else StubProvider()
