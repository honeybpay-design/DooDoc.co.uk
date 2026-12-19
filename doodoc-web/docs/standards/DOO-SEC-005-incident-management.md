# DOO-SEC-005 Incident management

| | |
|---|---|
| Version | 0.1 draft (2026-12-19) |
| Owner | **[DECIDE]** information security owner |
| Approved by / date | (not yet approved) |
| Next review | 12 months, and after every serious incident |
| ISO 27001:2022 | 5.5, 5.24 to 5.28, 6.8 |

This replaces and extends section 5 of `docs/legal/INTERNAL_PROCEDURES.md` (personal data breach), which stays as the short
version for non-technical staff.

## 1. What counts

An **event** is anything odd. An **incident** is an event that harms, or could harm, the confidentiality, integrity or availability of
customer data or the service. Examples: someone saw another customer's data; a laptop is lost; a key was pasted into chat; sign-in
failures spike; data was exported in bulk; the service is down; a supplier tells us of their own breach; a customer reports a fake
e-mail that uses our name.

## 2. How to report

Anyone, at any time: tell the information security owner by phone or message, then write it down. **[DECIDE: phone number and
backup person.]** Do not try to fix it quietly first and do not delete anything that may be evidence. Customers and researchers
report to the security contact address (`security.txt`, **to be created**).

## 3. Severity

| Level | Meaning | First response within |
|---|---|---|
| **1 Critical** | Customer data exposed or altered, or total outage, or active attack | 1 hour, any time of day |
| **2 High** | Likely exposure or serious fault, workaround exists | 4 hours (working day) |
| **3 Medium** | Contained issue, no sign data was exposed | 1 working day |
| **4 Low** | Near miss, policy slip | 1 week |

## 4. Steps

1. **Record** the time you learned of it, who found it, what you know. Start a log and keep adding to it.
2. **Contain.** Stop the harm: revoke sessions or keys, block the route, disable the feature, take the app offline if needed.
   Prefer reversible steps. Keep logs and copies.
3. **Assess.** What data, whose, how many, how bad? Is personal data involved? Could it harm people (fraud, distress, loss)?
4. **Decide notifications** (section 5), with the director.
5. **Fix and recover.** Remove the cause, restore from a known good state if needed (DOO-SEC-007), rotate anything that may have leaked.
6. **Review** within 10 working days: what happened, why, what stops it happening again, who does it by when. Keep the review.

## 5. Telling people

- **ICO:** within **72 hours of becoming aware** of a personal data breach, unless it is unlikely to risk people's rights and
  freedoms. If we do not report, we write down why. Our ICO registration is in `frontend/src/company.ts`.
- **Affected customers:** without undue delay when the breach is likely to be a high risk to them. Say what happened, what data,
  what we have done, what they should do, who to contact. No spin.
- **Suppliers, Stripe, the bank or police** where they are involved. Action Fraud for fraud. NCSC for serious cyber attacks.
- **Insurer** if there is a policy. **[DECIDE]**
- Do not announce or deny anything publicly before the director agrees.

Customers hear it from us, in plain words, before they read it elsewhere.

## 6. Practice

Run one tabletop exercise a year: a made-up scenario, walked through step by step, with the gaps written down. The first one is due
before any certification audit. Suggested first scenarios: a stolen customer session; a leaked Stripe key; Azure region outage;
a faulty release that shows one customer another's invoices.

## 7. Gaps today

Security alert rules are written (`infrastructure/azure/alerts.bicep`: failed sign-in spikes, rejected sessions and rate limits, many
downloads or erasures) and the API logs the events they count (`backend/app/security_log.py`). **They are not deployed yet**: deploy
alerts.bicep to each environment and test one by hand. The thresholds are starting guesses; tune them after a few weeks of real traffic.
No contact list. No exercise done.

## 8. Records

Incident log and review for each incident (even near misses); ICO decision notes; exercise notes; contact list.
