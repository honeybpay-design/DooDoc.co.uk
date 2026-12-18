# Legal review brief (prepared 2026-12-18)

This is research and an implementation record, **not legal advice**. Findings marked (secondary) come from law-firm
commentary, not from the legislation itself; confirm them. Anything about the company itself (name, number, ICO
registration) was **not** looked up online; it comes from `frontend/src/company.ts` and must be verified by the owner.

## 1. Rules we built to

### 1.1 UK subscription contracts regime (DMCC Act 2024, Part 4 Chapter 2, and SI 2026/1275)
In force for contracts **entered into on or after 1 January 2027**. DooDoc's monthly and yearly memberships are subscription
contracts (auto-renewing digital content). Source for everything below: the final GOV.UK guidance published 10 December 2026
(link in section 5). One law firm reported that, on 16 December 2026, the commencement order for section 254 had not yet
been found, so the date could still move (secondary). We built to the rules regardless.

| Requirement (guidance section) | How it is met |
|---|---|
| Key pre-contract information, together, set apart, readable without clicking, as close as possible to the buy button (4.1, Annex A) | `keyInformation()` in `frontend/src/plans.ts`, shown inside each plan card on the Pricing page, and as a box in Terms section 5 |
| Full pre-contract information, made available by a prominent link, and **given** on a durable medium before supply starts (4.2, Annex B) | Links to Terms, refund policy, privacy and complaints beside the button; confirmation email after payment (`notices.confirmation`) |
| Last step has an express acknowledgement of the duty to pay (4.3) | Stripe Checkout "Subscribe" button; custom text restates automatic renewal |
| Reminder timeframe stated in the key information (4.4.2) | 7-14 days (monthly, every sixth renewal) and 31-45 plus 7-14 days (yearly) |
| Reminder notices: monthly plans about every 6 months; yearly plans two before each renewal; durable medium; prescribed contents (4.4, Annex C) | `app/billing/reminders.py` (daily-ish job in the API process) and `notices.reminder`; progress recorded on the Stripe subscription |
| Easy exit: straightforward, no unneeded steps, online if sold online, no compulsory feedback form (4.5) | "Manage or cancel your membership" opens Stripe's portal; cancelling by clear statement (email) also accepted. **Stripe portal must be configured as in the launch checklist** |
| End-of-contract notice within 24 hours (online) or 3 working days (4.6) | Webhook sends `notices.end_of_contract` when cancellation is requested |
| Initial 14-day cooling-off; for digital-content-only contracts it can be waived with express consent **and** written confirmation, before supply begins (6.2.3) | Separate tick box on the Pricing page that the server insists on; consent time and Terms version stored on the Checkout Session and the subscription; confirmation email sent before the cookie is set |
| Renewal cooling-off (14 days) after a renewal onto 12 months or more, with a notice on day 1; **cannot be waived**; refund less proportionate use (6.3, 6.4, 7.4) | Webhook sends `notices.cooling_off` on yearly `invoice.paid` (renewal); Refunds policy explains the refund; refunds are done by hand in Stripe |
| Cancel for breach of duties (key info, reminders, exit) within 12 months, refund since the relevant date (5) | Described in the Refunds policy |
| Refunds within 14 days, same payment method (7) | Refunds policy |

Consent cannot be inferred from accepting the terms or a pre-ticked box (guidance footnote 55), which is why the tick box is
separate from Stripe's Terms checkbox and starts unticked.

### 1.2 Consumer Contracts Regulations 2013
Digital content: the right to cancel is lost only after express consent and acknowledgement, and the trader's confirmation
of both (regulations 16(3), 37). Otherwise the consumer pays nothing for content supplied in the 14 days. Same design as
1.1 (the Regulations still govern the pre-2027 world and the general information duties).

### 1.3 UK GDPR, Data Protection Act 2018 and the Data (Use and Access) Act 2025
- Privacy notice: controller, purposes, lawful bases, recipients, transfers, retention, rights (`privacy.md`).
- **Complaints to the controller:** since 19 June 2026 every controller must offer a way to complain, acknowledge within
  30 days, handle without undue delay, tell the person the outcome and about the right to go to the ICO, and keep records
  (ICO guidance, February 2026). Built: `complaints.md` (acknowledge within 5 working days, outcome normally within 28 days),
  referenced from the privacy notice and the Pricing page. A written internal procedure and staff briefing are still needed.
- Data protection fee: tier 1 is £52 a year (£47 by direct debit) for turnover up to £632,000 or up to 10 staff (secondary,
  checked against ICO fee pages); paid since 30 September 2026 to the Information Commission (secondary). Both the site and
  `company.ts` show registration number ZC178845. The owner supplied the ICO certificate on 2026-12-18 (registered 21 June 2026, expires 20 June 2027; name and address match). The certificate lists a Data Protection Officer that the privacy notice does not mention: solicitor to confirm.

### 1.4 PECR (cookies)
One cookie (`doodoc_member`) used only to keep a paying member signed in. ICO guidance (finalised 29 April 2026) says the
strictly-necessary exemption covers authentication cookies if used only for that, so no consent banner. It must stay that way:
any analytics, advertising or "helpful" use of the cookie, or any new cookie, changes the answer. The privacy notice says so.

### 1.5 Other
- E-commerce and company disclosure: name, number, registered office, email shown in the footer and Terms.
- Consumer Rights Act 2015 (digital content quality, remedies): summarised in Terms section 10 and the Refunds policy.
- Accessibility: no audit yet (stated on the site). Equality Act 2010 applies to service providers; WCAG 2.2 AA is the target.

## 2. Decisions made on your behalf (change any of them)
1. **Everyone is treated as a consumer**, including sole traders buying for their business (Terms section 3). A sole trader who
   buys for business purposes may not legally be a consumer, but we cannot tell at checkout.
2. **Digital-content waiver:** we ask for the waiver, so there is no refund in the first 14 days except for faults. The
   alternative, no waiver and a proportionate refund on request, is kinder to customers and costs only a little revenue.
3. **Reminder windows:** 7-14 days (monthly every sixth renewal, yearly second reminder) and 31-45 days (yearly first reminder).
4. **Price changes:** 30 days' notice by email, customer may leave first. (A price change also needs a reminder-compatible process.)
5. **Complaints:** acknowledge within 5 working days, outcome normally within 28 days. No out-of-court dispute resolution scheme joined.
6. **No free trials or introductory discounts.** The rules add a reminder and renewal cooling-off for those; the reminder code
   does not handle them, so extend it first.
7. **Retention:** server logs 90 days; billing, consent and notice records 6 years; messages and complaints 2 years.
8. **Liability clause** (Terms section 10) is deliberately modest and consumer-friendly; a solicitor should settle it.
9. **Governing law:** England and Wales, with the Scotland and Northern Ireland local-courts wording.

## 3. Questions only a solicitor (or regulator) can answer
1. **Is any DooDoc output "tax advice" by way of business?** Businesses giving tax advice to others must be supervised for
   anti-money-laundering by HMRC or a professional body; people giving only generic basic tax information are outside. A
   personalised estimate may or may not be generic. If it is in scope, registration (HMRC fees and checks) is needed before
   trading, and trading unregistered is an offence. Also confirm no FCA perimeter issue. The "Tax-To-Grow" refund articles should
   be reviewed with the same question.
2. Is our waiver wording and confirmation email compliant, and does the confirmation need to be received *before* access, not
   just sent? (We send it just before setting the cookie; if the send fails we still admit a paying customer and log an error.)
3. Is a sole trader a consumer for these purposes, and should the Terms say anything different for business buyers?
4. Does the contract list need a clause for the proportionate refund calculation on renewal cooling-off (we use price x days / 365)?
5. Is "within 24 hours" for end-of-contract notices met by a webhook email? (Normally seconds, but it depends on Stripe delivery.)
6. Professional indemnity insurance: cover for inaccurate estimates and educational content.
7. Data processing agreements with Stripe, Microsoft and the email provider, and the international transfer mechanism for each.
8. Final wording of the liability, suspension and price-change clauses.

## 4. Open items before taking money
- Solicitor sign-off, then set `LEGAL_REVIEWED = true` and tag the release with `LEGAL_VERSION`.
- Owner verifies the company number and registered office on Companies House. ICO registration confirmed from the owner's certificate (renewal due by 20 June 2027).
- Email: SMTP provisioned, SPF/DKIM/DMARC on doodoc.co.uk, one real send test. Membership stays closed until SMTP works.
- Stripe: Terms URL in Public details (test and live), Customer portal configured (see the launch checklist), webhook events set.
- Internal complaints procedure and a refund procedure (who, how, within 14 days).
- Re-check the commencement date of the subscription rules and the final guidance text immediately before launch.

## 5. Sources
- GOV.UK, [Guidance on the subscription contracts rules (DMCCA and SCRs)](https://assets.publishing.service.gov.uk/media/6acf97da2de3184ccf8b814e/subscription-contracts-rules-guidance.pdf) (final, 10 December 2026). Read in full for sections 4, 6, 7 and Annexes A-C.
- [The Consumer Subscription Contracts (Cancellation and Information) Regulations 2026, SI 2026/1275](https://www.legislation.gov.uk/uksi/2026/1275/made).
- [Consumer Contracts Regulations 2013, regulation 37](https://www.legislation.gov.uk/uksi/2013/3134/regulation/37) (digital content) and regulation 36 (services).
- Law-firm commentary (secondary): [Osborne Clarke](https://www.osborneclarke.com/insights/draft-regulations-set-out-uk-dmcca-subscription-contracts-regime-ahead-2027-launch), [Bird & Bird](https://www.twobirds.com/en/insights/2026/uk/subscription-contract-changes-to-be-brought-forward-to-january-2027), [Baker McKenzie](https://connectontech.bakermckenzie.com/uk-subscription-contracts-three-new-consumer-notices-traders-must-get-right/).
- ICO: [storage and access technologies, exceptions](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guidance-on-the-use-of-storage-and-access-technologies/what-are-the-exceptions/); [data protection fee](https://ico.org.uk/for-organisations/data-protection-fee/data-protection-fee/); [DUAA complaints, one month to go](https://ico.org.uk/about-the-ico/media-centre/news-and-blogs/2026/05/one-month-to-go-what-businesses-need-to-know-to-meet-new-data-law).
- GOV.UK, [accountancy service provider money laundering registration](https://www.gov.uk/guidance/money-laundering-regulations-accountancy-service-provider-registration).
- Stripe, [Checkout policies and terms acceptance](https://docs.stripe.com/payments/checkout/customization/policies).
