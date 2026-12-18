"""Renewal reminders (UK subscription rules): an email before certain renewal payments.

- Monthly plans: before every sixth renewal payment (the last one in each "relevant six-month period"), 7-14 days ahead.
- Yearly plans: two reminders before each renewal, 31-45 days ahead and 7-14 days ahead.
- Nothing for a subscription that is set to end (no renewal payment is coming).
We do not offer free trials or discounted introductory periods. If we ever do, the rules need an extra reminder
before the first full-price payment, and this module must be extended first.

Runs inside the API process (like the GOV.UK updates worker): a check every few hours. The record of which reminder has
been sent lives on the Stripe subscription (metadata), so there is no database and a restart never re-sends.
Two replicas can occasionally both send one; a duplicate reminder is harmless, a missing one is not.
Run once by hand:  python -m app.billing.reminders --once [--dry-run]
Environment: REMINDERS_POLL=0 turns it off; REMINDERS_POLL_SECONDS sets the interval (default 6 hours, minimum 600).
"""
import asyncio
import logging
import os
import random
import sys
from datetime import UTC, date, datetime

from . import notices
from .mailer import load_mailer
from .settings import load_settings

log = logging.getLogger("doodoc.reminders")


def _d(ts: int) -> date:
    return datetime.fromtimestamp(ts, UTC).date()


def months_between(start: date, end: date) -> int:
    """Whole months from start to end, tolerating month-end anchoring (31 Jan -> 28 Feb -> 31 Mar)."""
    return round((end - start).days / 30.4375)


def due_stages(sub: dict, today: date) -> list[str]:
    """Which reminders ('early', 'late') should go out today for this subscription."""
    if sub.get("cancel_at_period_end") or not sub.get("period_end"):
        return []
    renewal = _d(sub["period_end"])
    days = (renewal - today).days
    stages: list[str] = []
    if sub["interval"] == "year":
        if notices.REMINDER_EARLY[0] <= days <= notices.REMINDER_EARLY[1]:
            stages.append("early")
        if notices.REMINDER_LATE[0] <= days <= notices.REMINDER_LATE[1]:
            stages.append("late")
    elif sub["interval"] == "month":
        if months_between(_d(sub["start"]), renewal) % 6 == 0 and notices.REMINDER_LATE[0] <= days <= notices.REMINDER_LATE[1]:
            stages.append("late")
    done = sub.get("metadata") or {}
    return [s for s in stages if done.get(f"reminder_{s}") != str(sub["period_end"])]


def run_once(gw, mailer, today: date | None = None, dry_run: bool = False) -> dict:
    """Send every reminder that is due. Returns counts; never raises for one bad subscription."""
    today = today or datetime.now(UTC).date()
    counts = {"checked": 0, "sent": 0, "failed": 0}
    for sub in gw.active_subscriptions():
        counts["checked"] += 1
        for stage in due_stages(sub, today):
            try:
                to = gw.customer_email(sub["customer"])
                if not to:
                    raise ValueError("customer has no email address")
                subject, body = notices.reminder(sub["plan"], sub["interval"], sub["amount_pence"], _d(sub["period_end"]),
                                                 sub.get("previous_pence"), gw.s.base_url)
                if not dry_run:
                    mailer.send(to, subject, body)
                    gw.mark_reminded(sub["id"], f"reminder_{stage}", str(sub["period_end"]))
                counts["sent"] += 1
            except Exception as e:
                counts["failed"] += 1
                log.error("renewal reminder failed for subscription %s (%s): %s", sub.get("id"), stage, type(e).__name__)
    if counts["failed"]:
        log.error("renewal reminders: %(checked)d checked, %(sent)d sent, %(failed)d FAILED", counts)
    else:
        log.info("renewal reminders: %(checked)d checked, %(sent)d sent", counts)
    return counts


def interval() -> float:
    try:
        return max(600.0, float(os.environ.get("REMINDERS_POLL_SECONDS", "21600")))
    except ValueError:
        return 21600.0


def enabled() -> bool:
    return os.environ.get("REMINDERS_POLL", "1") != "0"


def _run(get_gateway) -> None:
    mailer, gw = load_mailer(), get_gateway()
    if gw is None or mailer is None:
        return  # billing or email not switched on in this environment
    run_once(gw, mailer)


async def run_forever(get_gateway, every: float | None = None) -> None:
    every = every or interval()
    await asyncio.sleep(random.uniform(60, 300))  # let the app settle; spread replicas apart
    while True:
        try:
            await asyncio.to_thread(_run, get_gateway)
        except Exception:  # never let one bad pass stop the worker
            log.exception("renewal reminder pass failed")
        await asyncio.sleep(every)


def start(get_gateway) -> "asyncio.Task | None":
    return asyncio.create_task(run_forever(get_gateway)) if enabled() else None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    from .. import membership
    mail, gateway = load_mailer(), membership.get_gateway()
    if load_settings() is None or gateway is None or mail is None:
        sys.exit("Billing and SMTP must be configured (see app/billing/settings.py and mailer.py).")
    print(run_once(gateway, mail, dry_run="--dry-run" in sys.argv))
