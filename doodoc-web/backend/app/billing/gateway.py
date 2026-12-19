"""Thin wrapper over the Stripe SDK so the rest of the app (and the tests) depend on a small interface."""
import stripe

from .settings import BillingSettings

HTTP_TIMEOUT = 5  # seconds per Stripe request


class StripeGateway:
    def __init__(self, s: BillingSettings):
        self.s = s
        # Explicit short timeout and one retry: the SDK default is 80 seconds, long enough to exhaust the server's
        # worker threads if Stripe is slow.
        client = stripe.StripeClient(s.secret_key, max_network_retries=1,
                                     http_client=stripe.new_default_http_client(timeout=HTTP_TIMEOUT))
        self.client = getattr(client, "v1", client)  # newer SDKs namespace the API under .v1

    def create_checkout(self, price_id: str, success_url: str, cancel_url: str, interval: str = "month",
                        metadata: dict | None = None, client_reference_id: str | None = None,
                        customer: str | None = None, customer_email: str | None = None) -> str:
        """`metadata` records what the customer agreed to (plan, interval, time of consent, version of the Terms) and which
        workspace is buying. It is stored on both the Checkout Session and the subscription, as our proof of consent and so
        every later Stripe event can be routed to the right workspace."""
        params = {
            "mode": "subscription",
            "line_items": [{"price": price_id, "quantity": 1}],
            "success_url": success_url, "cancel_url": cancel_url,
            "billing_address_collection": "auto",
            "custom_text": {"submit": {"message": f"Your membership renews automatically every {interval} until you end it. "
                                                  "You can end it at any time online from the Membership page."}},
        }
        if client_reference_id:
            params["client_reference_id"] = client_reference_id
        if customer:
            params["customer"] = customer
        elif customer_email:
            params["customer_email"] = customer_email
        if metadata:
            params["metadata"] = metadata
            params["subscription_data"] = {"metadata": metadata}
        if self.s.terms_url:
            params["consent_collection"] = {"terms_of_service": "required"}
            params["custom_text"]["terms_of_service_acceptance"] = {
                "message": f"I agree to the [Terms of use]({self.s.terms_url}) and have read the "
                           f"[refund policy]({self.s.base_url}/#/refunds)."}
        return self.client.checkout.sessions.create(params=params).url

    def get_checkout(self, session_id: str) -> dict:
        s = self.client.checkout.sessions.retrieve(session_id)
        details = getattr(s, "customer_details", None)
        return {"status": s.status, "payment_status": s.payment_status, "customer": s.customer, "mode": s.mode,
                "subscription": getattr(s, "subscription", None), "client_reference_id": getattr(s, "client_reference_id", None),
                "email": getattr(details, "email", None) if details else None,
                "metadata": dict(getattr(s, "metadata", None) or {})}

    def amount_pence(self, price_id: str) -> int:
        return self.client.prices.retrieve(price_id).unit_amount

    def customer_email(self, customer_id: str) -> str | None:
        return getattr(self.client.customers.retrieve(customer_id), "email", None)

    def active_subscriptions(self):
        """Yield one plain dict per active subscription (for the reminder job). The latest invoice gives the previous payment."""
        listing = self.client.subscriptions.list(params={"status": "active", "limit": 100, "expand": ["data.latest_invoice"]})
        for sub in listing.auto_paging_iter():
            item = sub["items"].data[0]
            key = next((k for k, pid in self.s.prices.items() if pid == item.price.id), None)
            if key is None:
                continue  # not one of our prices
            plan, interval = key.split(":")
            period_end = getattr(sub, "current_period_end", None) or getattr(item, "current_period_end", None)
            invoice = getattr(sub, "latest_invoice", None)
            yield {"id": sub.id, "customer": sub.customer, "plan": plan, "interval": interval,
                   "amount_pence": item.price.unit_amount, "period_end": period_end, "start": sub.start_date,
                   "cancel_at_period_end": bool(sub.cancel_at_period_end),
                   "previous_pence": getattr(invoice, "amount_paid", None) if invoice and not isinstance(invoice, str) else None,
                   "metadata": dict(getattr(sub, "metadata", None) or {})}

    def mark_reminded(self, subscription_id: str, key: str, value: str) -> None:
        self.client.subscriptions.update(subscription_id, params={"metadata": {key: value}})

    def get_subscription(self, subscription_id: str) -> dict:
        """The subscription as Stripe has it right now, in the shape billing.state uses."""
        from .state import normalize
        return normalize(self.client.subscriptions.retrieve(subscription_id), self.s.prices)

    def cancel_subscription(self, subscription_id: str) -> None:
        """End a subscription now (used when a member deletes their account). No automatic refund. A subscription Stripe
        no longer has counts as already ended."""
        try:
            self.client.subscriptions.cancel(subscription_id)
        except stripe.InvalidRequestError as e:
            if getattr(e, "code", None) != "resource_missing":
                raise

    def portal_url(self, customer_id: str, return_url: str) -> str:
        return self.client.billing_portal.sessions.create(
            params={"customer": customer_id, "return_url": return_url}).url

    def verify_event(self, payload: bytes, signature: str) -> dict:
        return stripe.Webhook.construct_event(payload, signature, self.s.webhook_secret)
