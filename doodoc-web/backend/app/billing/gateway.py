"""Thin wrapper over the Stripe SDK so the rest of the app (and the tests) depend on a small interface."""
import stripe

from .settings import BillingSettings

ACTIVE = {"active", "trialing"}


class StripeGateway:
    def __init__(self, s: BillingSettings):
        self.s = s
        client = stripe.StripeClient(s.secret_key)
        self.client = getattr(client, "v1", client)  # newer SDKs namespace the API under .v1

    def create_checkout(self, price_id: str, success_url: str, cancel_url: str) -> str:
        params = {
            "mode": "subscription",
            "line_items": [{"price": price_id, "quantity": 1}],
            "success_url": success_url, "cancel_url": cancel_url,
            "billing_address_collection": "auto",
            "custom_text": {"submit": {"message": "By subscribing you ask for immediate access to paid content. See our cancellation policy."}},
        }
        if self.s.terms_url:
            params["consent_collection"] = {"terms_of_service": "required"}
        return self.client.checkout.sessions.create(params=params).url

    def get_checkout(self, session_id: str) -> dict:
        s = self.client.checkout.sessions.retrieve(session_id)
        return {"status": s.status, "payment_status": s.payment_status, "customer": s.customer, "mode": s.mode}

    def tier_for(self, customer_id: str) -> str:
        """Highest tier among the customer's active subscriptions, else 'free'."""
        best, order = "free", {"free": 0, "standard": 1, "pro": 2}
        subs = self.client.subscriptions.list(params={"customer": customer_id, "status": "all", "limit": 20})
        for sub in subs.data:
            if sub.status not in ACTIVE:
                continue
            for item in sub["items"].data:
                tier = self.s.tier_by_price.get(item.price.id, "free")
                if order[tier] > order[best]:
                    best = tier
        return best

    def portal_url(self, customer_id: str, return_url: str) -> str:
        return self.client.billing_portal.sessions.create(
            params={"customer": customer_id, "return_url": return_url}).url

    def verify_event(self, payload: bytes, signature: str) -> dict:
        return stripe.Webhook.construct_event(payload, signature, self.s.webhook_secret)
