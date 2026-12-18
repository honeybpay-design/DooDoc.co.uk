# Internal procedures (draft, 2026-12-18)

For Honey-B2024 Ltd staff who handle DooDoc customers. It turns the promises on the public Complaints, Refunds and Privacy
pages into steps. **Written by an AI assistant, not reviewed by a lawyer.** Fill in the names in section 1, then keep this
file next to the legal texts; change it whenever those texts change.

## 1. Who does what (owner fills in)
| Role | Person | Backup |
|---|---|---|
| Customer inbox (hello@ and info@), first reply | ______ | ______ |
| Complaints owner (decides outcomes) | ______ | ______ |
| Refunds (has Stripe dashboard access) | ______ | ______ |
| Privacy requests and data incidents (the DPO named in the ICO register) | ______ | ______ |

Check the inboxes every working day. Put a holiday cover person in the backup column; the deadlines below do not pause.

## 2. Complaints (public promise: acknowledge within 5 working days, outcome normally within 28 days)
1. **Log it** the day it arrives in a complaints record (a spreadsheet is enough): date received, name and subscription email,
   what happened, what the customer wants, channel (email, post, phone), who owns it.
2. **Acknowledge in writing within 5 working days** (aim for 1). Say who is handling it and when they will hear next.
3. **Investigate.** Look at the Stripe customer, the confirmation and notice emails that were sent, and the logs
   (Application Insights, search by time; logs hold no email addresses, so use the Stripe customer's timeline).
4. **Outcome in writing within 28 days**: what was found, what is being done (refund, correction, apology) or why nothing
   changes, and that the customer can complain to the ICO if it is about personal information. If more time is needed,
   write before day 28 with the reason and a new date.
5. **Close and record**: outcome, date, money returned, and one line on what to change in the product or texts.
6. **Review monthly**: count complaints by cause. Two of the same cause means a fix, not another apology.
7. Adjustments: if someone asks for another format or channel, give it. A person may complain through a representative if they
   confirm that in writing.

## 3. Refunds and cancellations (public promise: refund within 14 days of the day the customer cancels)
**Day count starts the day the customer tells us (email, portal, or any clear words), not the day we reply.**

| Situation | Action |
|---|---|
| Customer wants to stop | Point to "Manage or cancel your membership" on the Membership page; if they cannot, cancel for them in Stripe (cancel at period end) and email the end date. No refund of the current paid period. |
| First 14 days, access was started with the ticked consent and confirmation email | No right to cancel; no refund unless the faulty-service route below applies. |
| First 14 days and we **cannot show** the consent tick or the confirmation email | Refund in full and cancel (the Refunds page says they would not pay for content used). Check the Stripe session metadata for the consent record first. |
| Yearly plan, within 14 days after a **renewal** | Refund pro rata: we keep price x (days since renewal / 365) and refund the rest. Example: £70, cancelled after 4 days, keep £70 x 4/365 = £0.77, refund £69.23. Cancel the subscription. |
| We missed a notice (no reminder, no cooling-off notice, no end notice) or made ending hard | Refund payments taken since the problem, up to 12 months back. Escalate to the complaints owner and log it. |
| Faulty or misdescribed content | Fix first; if it cannot be fixed, refund or reduce the price (Consumer Rights Act 2015). |

How to refund: Stripe dashboard, open the payment, Refund, choose the amount, reason "requested by customer". Refund goes back
to the original payment method. **Confirm by email the same day** with the amount and the date, and note it in the record.
Do not promise anything outside this table without the complaints owner.

## 4. Privacy requests (customer asks to see, correct or delete their data)
1. Log the request the day it arrives and confirm who is asking (they must write from the subscription email).
2. Answer within **one month**. Data we hold is limited: Stripe customer and subscription records, consent and notice records,
   emails we sent. Figures typed into the calculator or invoice tool are not stored.
3. Deleting: Stripe holds payment records we must keep for tax (6 years); explain what is kept and why.
4. Log the outcome.

## 5. Something went wrong with personal data (breach)
1. Tell the privacy owner at once. Write down what, when, how many people, what data.
2. If it risks people's rights and freedoms, **report to the ICO within 72 hours of becoming aware** (ico.org.uk report a breach;
   0303 123 1113). If it is high risk to the people affected, tell them without undue delay.
3. Contain it (rotate the secret, take the endpoint offline), then record what was done.

## 6. Launch-week routine
- Daily: inboxes, Stripe failed payments and disputes, the Azure alert emails, the reminder job heartbeat (alert fires if it is
  silent for 12 hours).
- Weekly: open complaints list, refunds given and why, anything that looks like a pattern.
