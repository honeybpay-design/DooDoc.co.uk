"""Stripe Billing, checkout sessions & HMAC-verified webhook handler."""

from __future__ import annotations

from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel

from ..auth import AuthenticatedUser, current_user
from ..config import ONE_OFF_SERVICES, PLANS, get_settings
from ..db import get_feature_flag, log_audit, member_transaction, raw_transaction
from integrations.stripe import StripeBillingAdapter

router = APIRouter(tags=["billing-stripe"])


class CheckoutRequest(BaseModel):
    plan_code: Literal["free", "plus", "pro", "business", "accountant"]


@router.get("/v1/billing/plans")
def get_plans() -> dict[str, Any]:
    return {
        "currency": "GBP",
        "plans": list(PLANS.values()),
        "one_off_services": ONE_OFF_SERVICES,
        "note": "Illustrative 2027 commercial baseline; verify VAT treatment before launch.",
    }


@router.get("/v1/billing/subscription")
def get_subscription(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        sub = conn.execute(
            "SELECT * FROM doodoc.subscriptions WHERE owner_id = %s",
            (member["id"],),
        ).fetchone()
        plan_code = sub["plan_code"] if sub else member.get("plan", "free")
        return {
            "plan": PLANS.get(plan_code, PLANS["free"]),
            "status": sub["status"] if sub else "active",
            "current_period_end": str(sub["current_period_end"]) if sub and sub["current_period_end"] else None,
            "stripe_configured": bool(get_settings().stripe_secret_key),
        }


@router.post("/v1/billing/checkout")
def create_checkout(payload: CheckoutRequest, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        if not get_feature_flag(conn, "stripe_billing"):
            raise HTTPException(status_code=503, detail="Billing is currently paused")

        if payload.plan_code == "free":
            conn.execute(
                """INSERT INTO doodoc.subscriptions (id, owner_id, plan_code, status)
                   VALUES (%s, %s, 'free', 'active')
                   ON CONFLICT (owner_id) DO UPDATE SET plan_code = 'free', status = 'active', updated_at = now()""",
                (uuid4(), member["id"]),
            )
            conn.execute("UPDATE doodoc.members SET plan = 'free' WHERE id = %s", (member["id"],))
            return {"mode": "immediate_downgrade", "plan_code": "free", "checkout_url": None}

        adapter = StripeBillingAdapter()
        session = adapter.create_checkout_session(
            member_id=str(member["id"]),
            email=member["email"],
            plan_code=payload.plan_code,
        )
        log_audit(
            conn,
            owner_id=member["id"],
            actor_id=str(member["id"]),
            actor_role=member["role"],
            action="billing.checkout_created",
            resource_type="subscription",
            metadata={"plan_code": payload.plan_code, "mode": session["mode"]},
        )
        return session


@router.post("/v1/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
) -> dict[str, str]:
    raw_body = await request.body()
    adapter = StripeBillingAdapter()
    event = adapter.verify_and_parse_webhook(raw_body, stripe_signature)
    event_type = event.get("type", "")
    data_obj = (event.get("data") or {}).get("object") or {}
    meta = data_obj.get("metadata") or {}
    member_id = meta.get("member_id")
    plan_code = meta.get("plan_code")

    if event_type in {"checkout.session.completed", "customer.subscription.updated"} and member_id and plan_code in PLANS:
        with raw_transaction() as conn:
            conn.execute(
                """INSERT INTO doodoc.subscriptions (id, owner_id, plan_code, status, stripe_customer_id, stripe_subscription_id)
                   VALUES (%s, %s, %s, 'active', %s, %s)
                   ON CONFLICT (owner_id) DO UPDATE SET
                     plan_code = EXCLUDED.plan_code,
                     status = 'active',
                     stripe_customer_id = COALESCE(EXCLUDED.stripe_customer_id, doodoc.subscriptions.stripe_customer_id),
                     stripe_subscription_id = COALESCE(EXCLUDED.stripe_subscription_id, doodoc.subscriptions.stripe_subscription_id),
                     updated_at = now()""",
                (uuid4(), member_id, plan_code, data_obj.get("customer"), data_obj.get("subscription")),
            )
            conn.execute("UPDATE doodoc.members SET plan = %s WHERE id = %s", (plan_code, member_id))
            log_audit(
                conn,
                owner_id=member_id,
                actor_id="stripe_webhook",
                actor_role="system",
                action="billing.subscription_activated",
                resource_type="subscription",
                metadata={"plan_code": plan_code, "event_type": event_type},
            )
    elif event_type == "customer.subscription.deleted" and member_id:
        with raw_transaction() as conn:
            conn.execute(
                "UPDATE doodoc.subscriptions SET status = 'canceled', plan_code = 'free', updated_at = now() WHERE owner_id = %s",
                (member_id,),
            )
            conn.execute("UPDATE doodoc.members SET plan = 'free' WHERE id = %s", (member_id,))

    return {"status": "processed"}
