"""The emails the UK subscription rules (Digital Markets, Competition and Consumers Act 2024, Part 4 Chapter 2,
in force for contracts made from 1 January 2027) and the Consumer Contracts Regulations 2013 require us to send:

- confirmation of the customer's consent to start straight away (before access begins),
- a reminder before certain renewal payments,
- a cooling-off notice when a yearly plan renews,
- an end-of-contract notice after the customer ends their membership.

Each builder returns (subject, body). Plain text, because the required information must come first and be more
prominent than anything else in the message, so there is no marketing and no layout. The timings promised here
(REMINDER_*) must match the Terms and the Pricing page (frontend/src/plans.ts; a test keeps them in step).
"""
from datetime import date, timedelta

OPERATOR = "Honey-B2024 Ltd"
SUPPORT = "hello@doodoc.co.uk"
LEGAL_VERSION = "1.0 (18 December 2026)"  # must equal LEGAL_VERSION in frontend/src/plans.ts

# Windows, in days before the renewal payment, in which a reminder is sent.
REMINDER_LATE = (7, 14)    # monthly plans (every sixth renewal) and yearly plans (second reminder)
REMINDER_EARLY = (31, 45)  # yearly plans (first reminder)
COOLING_OFF_DAYS = 14

PLAN_NAME = {"standard": "Standard", "pro": "Pro"}
PERIOD = {"month": "month", "year": "year"}


def money(pence: int) -> str:
    return f"£{pence // 100}" if pence % 100 == 0 else f"£{pence / 100:.2f}"


def long_date(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def _manage(base_url: str) -> str:
    return (f'Go to {base_url}/#/pricing and choose "Manage or cancel your membership". You do not need to give a reason. '
            f"You can also tell us in any clear way, for example by email to {SUPPORT}.")


def _sign_off() -> str:
    return f"\n{OPERATOR} (DooDoc)\nQuestions: {SUPPORT}\n"


def confirmation(plan: str, interval: str, amount_pence: int, consented_at: str, base_url: str) -> tuple[str, str]:
    per, name = PERIOD[interval], PLAN_NAME.get(plan, plan)
    body = (
        f"We have received your request to start your DooDoc {name} membership straight away.\n\n"
        "WHAT YOU AGREED TO\n"
        "- You asked for your membership to start straight away.\n"
        "- You understood that once your access starts you lose your 14-day right to cancel.\n"
        f"- You agreed at: {consented_at} (version {LEGAL_VERSION} of our Terms).\n\n"
        "YOUR MEMBERSHIP\n"
        f"- Plan: {name}, {money(amount_pence)} every {per}.\n"
        f"- It renews automatically every {per} until you end it. There is no minimum period.\n"
        f"- The least you can pay is {money(amount_pence)} (one {per}).\n"
        + (f"- We will email you two reminders before each renewal, one {REMINDER_EARLY[0]} to {REMINDER_EARLY[1]} days before and one "
           f"{REMINDER_LATE[0]} to {REMINDER_LATE[1]} days before. When a yearly plan renews you get a new 14-day right to cancel, and we will email you about it.\n"
           if interval == "year" else
           f"- We will email you a reminder about every six months, {REMINDER_LATE[0]} to {REMINDER_LATE[1]} days before a renewal payment.\n")
        + "\nHOW TO END YOUR MEMBERSHIP\n" + _manage(base_url) + "\n\n"
        f"Your Terms, refund policy and privacy notice are at {base_url}/#/terms, {base_url}/#/refunds and {base_url}/#/privacy.\n"
        "Keep this email as your record.\n" + _sign_off())
    return f"Your DooDoc {name} membership: confirmation of your choices", body


def reminder(plan: str, interval: str, amount_pence: int, renewal: date, previous_pence: int | None, base_url: str) -> tuple[str, str]:
    per, name = PERIOD[interval], PLAN_NAME.get(plan, plan)
    next_renewal = renewal.replace(year=renewal.year + 1) if interval == "year" else None
    if previous_pence is None or previous_pence == amount_pence:
        compare = f"- This is the same price as your last payment ({money(amount_pence)}).\n"
    else:
        diff = abs(amount_pence - previous_pence)
        compare = (f"- Your last payment was {money(previous_pence)}. This payment is {money(diff)} "
                   f"{'more' if amount_pence > previous_pence else 'less'}.\n")
    body = (
        f"YOUR DOODOC MEMBERSHIP RENEWS ON {long_date(renewal).upper()}.\n\n"
        f"We will take {money(amount_pence)} on {long_date(renewal)} unless you end your membership before then.\n\n"
        f"- Renewal payment: {money(amount_pence)}, on {long_date(renewal)}.\n"
        + compare
        + f"- After that we will take {money(amount_pence)} every {per} until you end your membership.\n"
        f"- If you do not end your membership before {long_date(renewal)}, you will have to pay at least {money(amount_pence)}.\n"
        + (f"- The next renewal after this one is on {long_date(next_renewal)}.\n" if next_renewal else
           "- After this renewal the next payment is one month later.\n")
        + f"\nHOW TO STOP THIS PAYMENT\nDo this before {long_date(renewal)}. " + _manage(base_url) + "\n"
        "You keep access until the end of the period you have paid for.\n"
        + ("\nWhen your yearly plan renews you will have a new 14-day right to cancel. We will email you about it on the day.\n"
           if interval == "year" else "")
        + _sign_off())
    return f"Reminder: your DooDoc {name} membership renews on {long_date(renewal)} for {money(amount_pence)}", body


def cooling_off(plan: str, amount_pence: int, renewed: date, base_url: str) -> tuple[str, str]:
    name = PLAN_NAME.get(plan, plan)
    ends = renewed + timedelta(days=COOLING_OFF_DAYS)
    daily = amount_pence / 365 / 100
    body = (
        f"YOUR DOODOC YEARLY MEMBERSHIP HAS RENEWED. YOU HAVE 14 DAYS TO CANCEL.\n\n"
        f"Your {name} membership is continuing for another year, and we have taken {money(amount_pence)}.\n\n"
        f"- You have a 14-day right to cancel, without penalty, and you do not need a reason.\n"
        f"- Your 14 days start on {long_date(renewed)} and end on {long_date(ends)}.\n"
        "- To cancel: " + _manage(base_url) + "\n\n"
        "IF YOU CANCEL\n"
        f"- Your membership ends when you cancel.\n"
        f"- We refund your payment less a fair amount for the days you have had access. That is about £{daily:.2f} a day, "
        "so if you cancel on day 4 we keep about four days' worth and refund the rest.\n"
        "- We pay the refund within 14 days, to the card you paid with.\n"
        + _sign_off())
    return "Your DooDoc yearly membership has renewed: your 14-day right to cancel", body


def end_of_contract(plan: str, ends: date, ended_now: bool, base_url: str) -> tuple[str, str]:
    name = PLAN_NAME.get(plan, plan)
    verb = "ended" if ended_now else "will end"
    body = (
        f"YOUR DOODOC MEMBERSHIP {verb.upper()} ON {long_date(ends).upper()}.\n\n"
        f"We have received your request to end your {name} membership. Your contract {verb} on {long_date(ends)}.\n\n"
        + ("" if ended_now else f"You keep access to your lessons until then. We will not take any more payments.\n\n")
        + f"If you think you are owed a refund, see {base_url}/#/refunds or email {SUPPORT}.\n"
        + _sign_off())
    return f"Your DooDoc membership {verb} on {long_date(ends)}", body
