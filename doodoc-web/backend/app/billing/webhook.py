"""Apply Stripe events to the stored subscription state.

Rules that keep this safe to replay:
- Every event id is recorded in webhook_events in the same transaction as its effect; an id seen before is skipped, so a
  redelivered or replayed event changes nothing a second time, and an event that fails half-way is not recorded (rolled
  back), so Stripe's retry applies it properly.
- Events can arrive out of order: a subscription event older than the state already stored is ignored.
- Only subscriptions for our own allow-listed prices are stored.
- Every event is routed to a workspace by the tenant id we put on the Checkout Session and subscription, or by the
  Stripe customer id recorded at first purchase. An event we cannot route is logged and dropped.
"""
import logging
import time

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import set_tenant
from ..models import BillingCustomer, Subscription, Tenant, WebhookEvent
from .state import dig, normalize

log = logging.getLogger("doodoc.billing")

SUBSCRIPTION_EVENTS = {"customer.subscription.created", "customer.subscription.updated", "customer.subscription.deleted"}
INVOICE_EVENTS = {"invoice.paid", "invoice.payment_failed"}


def _link_customer(db: Session, tenant_id: str, customer: str) -> bool:
    """Remember which workspace a Stripe customer belongs to. False if that customer is already another workspace's."""
    row = db.get(BillingCustomer, customer)
    if row is None:
        mine = db.scalar(select(BillingCustomer).where(BillingCustomer.tenant_id == tenant_id))
        if mine is None:
            db.add(BillingCustomer(stripe_customer_id=customer, tenant_id=tenant_id))
            db.flush()
        return True
    return row.tenant_id == tenant_id


def _store(db: Session, tenant_id: str, sub: dict, at: int, ignore_older: bool) -> bool:
    """Write the subscription row for a workspace. Returns False when the event is older than what is stored."""
    set_tenant(db, tenant_id)
    if sub["plan"] is None:
        log.warning("subscription ignored: not one of our prices (tenant=%s)", tenant_id)
        return False
    row = db.get(Subscription, tenant_id)
    if row is None:
        row = Subscription(tenant_id=tenant_id, stripe_customer_id=sub["customer"], stripe_subscription_id=sub["id"],
                           plan=sub["plan"], interval=sub["interval"], status=sub["status"], last_event_at=0)
        db.add(row)
    elif row.stripe_subscription_id != sub["id"] and row.status in ("active", "trialing", "past_due"):
        # A different subscription while one is live (should not happen: checkout refuses a second one). Keep the live one.
        log.error("second subscription ignored for tenant=%s", tenant_id)
        return False
    elif ignore_older and row.stripe_subscription_id == sub["id"] and at < row.last_event_at:
        return False
    row.stripe_customer_id, row.stripe_subscription_id = sub["customer"], sub["id"]
    row.plan, row.interval, row.status = sub["plan"], sub["interval"], sub["status"]
    row.current_period_end, row.cancel_at_period_end = sub["current_period_end"], sub["cancel_at_period_end"]
    row.last_event_at = max(row.last_event_at or 0, at)
    db.flush()
    return True


def apply_checkout(db: Session, gw, tenant_id: str, customer: str, subscription_id: str) -> None:
    """A completed Checkout for a workspace: remember the Stripe customer and store the subscription as Stripe has it now."""
    set_tenant(db, tenant_id)
    if db.get(Tenant, tenant_id) is None:
        log.error("checkout completed for an unknown workspace; ignored")
        return
    if not _link_customer(db, tenant_id, customer):
        log.error("checkout ignored: the Stripe customer already belongs to another workspace")
        return
    _store(db, tenant_id, gw.get_subscription(subscription_id), int(time.time()), ignore_older=False)
    log.info("subscription stored from checkout tenant=%s", tenant_id)


def _tenant_for(db: Session, customer: str | None, metadata_tenant: str | None) -> str | None:
    if customer:
        row = db.get(BillingCustomer, customer)
        if row:
            return row.tenant_id
    if metadata_tenant:
        set_tenant(db, metadata_tenant)
        if db.get(Tenant, metadata_tenant) is not None:
            if customer:
                _link_customer(db, metadata_tenant, customer)
            return metadata_tenant
    return None


def apply_event(db: Session, gw, event) -> str:
    """Returns 'duplicate' if this event id was already applied, 'ignored' if it is not ours to act on, else 'applied'."""
    event_id, typ = str(dig(event, "id")), str(dig(event, "type"))
    if db.get(WebhookEvent, event_id) is not None:
        log.info("Stripe event %s already applied; skipped", event_id)
        return "duplicate"
    try:
        db.add(WebhookEvent(event_id=event_id, event_type=typ[:80]))
        db.flush()
    except IntegrityError:   # the same event delivered twice at the same moment: the other delivery won
        db.rollback()
        log.info("Stripe event %s already applied; skipped", event_id)
        return "duplicate"
    obj = dig(event, "data", "object")
    created = int(dig(event, "created") or time.time())
    if typ == "checkout.session.completed":
        tenant = dig(obj, "client_reference_id") or dig(obj, "metadata", "tenant_id")
        if dig(obj, "mode") != "subscription" or not tenant or not dig(obj, "customer") or not dig(obj, "subscription"):
            log.warning("checkout event ignored: not a subscription checkout for a workspace")
            return "ignored"
        apply_checkout(db, gw, tenant, dig(obj, "customer"), dig(obj, "subscription"))
        return "applied"
    if typ in SUBSCRIPTION_EVENTS:
        sub = normalize(obj, gw.s.prices)
        tenant = _tenant_for(db, sub["customer"], sub["tenant_id"])
        if tenant is None:
            log.error("subscription event could not be routed to a workspace; ignored")
            return "ignored"
        _store(db, tenant, sub, created, ignore_older=True)
        return "applied"
    if typ in INVOICE_EVENTS:
        sub_id = dig(obj, "subscription") or dig(obj, "parent", "subscription_details", "subscription")
        tenant = _tenant_for(db, dig(obj, "customer"), None)
        if not sub_id or tenant is None:
            log.warning("invoice event ignored: no subscription or workspace")
            return "ignored"
        # An invoice event says a payment succeeded or failed; the subscription's resulting status is read back from Stripe.
        _store(db, tenant, gw.get_subscription(sub_id), created, ignore_older=False)
        return "applied"
    return "ignored"
