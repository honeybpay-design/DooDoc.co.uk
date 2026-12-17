"""Stripe Checkout & HMAC Webhook verification adapter."""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any
from uuid import uuid4

import stripe

from backend.app.config import PLANS, get_settings


class StripeBillingAdapter:
    def __init__(self) -> None:
        self.settings = get_settings()

    def create_checkout_session(self, *, member_id: str, email: str, plan_code: str) -> dict[str, Any]:
        plan = PLANS[plan_code]
        amount_pence = int(round(float(plan["monthly_gbp"]) * 100))

        if self.settings.stripe_secret_key and self.settings.stripe_secret_key.startswith("sk_"):
            stripe.api_key = self.settings.stripe_secret_key
            session = stripe.checkout.Session.create(
                mode="subscription",
                customer_email=email,
                line_items=[
                    {
                        "price_data": {
                            "currency": "gbp",
                            "unit_amount": amount_pence,
                            "recurring": {"interval": "month"},
                            "product_data": {"name": f"DooDoc {plan['name']}"},
                        },
                        "quantity": 1,
                    }
                ],
                metadata={"member_id": member_id, "plan_code": plan_code},
                success_url=f"{self.settings.app_base_url}/settings?billing=success&plan={plan_code}",
                cancel_url=f"{self.settings.app_base_url}/settings?billing=cancelled",
            )
            return {"mode": "stripe_checkout", "session_id": session.id, "checkout_url": session.url, "plan_code": plan_code}

        # Deterministic test-mode simulation when no Stripe API key is configured
        sim_id = f"cs_test_{uuid4().hex[:16]}"
        return {
            "mode": "test_simulation",
            "session_id": sim_id,
            "checkout_url": f"{self.settings.app_base_url}/settings?billing=simulated&plan={plan_code}&session_id={sim_id}",
            "plan_code": plan_code,
        }

    def verify_and_parse_webhook(self, raw_body: bytes, signature_header: str | None) -> dict[str, Any]:
        secret = self.settings.stripe_webhook_secret
        if secret:
            if not signature_header:
                raise ValueError("Missing Stripe-Signature header")
            if secret.startswith("whsec_") and hasattr(stripe, "Webhook"):
                return stripe.Webhook.construct_event(raw_body.decode("utf-8"), signature_header, secret)
            # Fallback HMAC check for custom test secrets
            expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, signature_header):
                raise ValueError("Invalid webhook signature")
        return json.loads(raw_body.decode("utf-8"))
