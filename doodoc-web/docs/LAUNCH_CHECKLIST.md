# Launch checklist (updated 2026-12-19)

## Accounts and entitlements build (2026-12-19) - code done and tested locally, NOT yet deployed anywhere
Plan names and matrix (owner-set): Free GBP 0 | Plus GBP 7/mo or 70/yr (all 9 lessons, saved invoices) | Pro GBP 14/mo or 140/yr (everything, unlimited saved invoices). Internal key for Plus is still `standard` (Stripe price keys, `STRIPE_PRICES`).
- [x] Sign-in with Microsoft Entra External ID: authorization code + PKCE, state, nonce, JWKS-verified ID token, server-side sessions in an HttpOnly/Secure/SameSite=Lax cookie (`backend/app/accounts/`). Proven against a local HTTP identity provider; not against a real Entra tenant.
- [x] Per-user workspace provisioned at first sign-in; `subscriptions` and `invoices` under deny-by-default row-level security (migration 0003); proven on PostgreSQL 16 with a non-superuser role (`tests/test_rls_postgres.py`, `tests/test_migrate_postgres.py`).
- [x] Stripe state stored server-side (`subscriptions`, `billing_customers`), webhook dedupe by event id, out-of-order protection, price allow-list; entitlements derived in `backend/app/entitlements.py`. The old cookie sign-in (emailed link) is removed.
- [x] Saved invoices API (402 for Free), lessons gated server-side, Account page, Pricing with Free card and comparison table, lesson URLs, unsaved-changes warning.
- [ ] **You**: create the Entra External ID customer tenant, user flow `SignUp_SignIn`, and web app registration (redirect URI `<PUBLIC_ORIGIN>/v1/auth/callback`); then run `infrastructure/scripts/enable_accounts.sh stg` (written, never run). Owner credentials never reach the web app: a one-off migration job creates the `doodoc_app` role.
- [x] Plus saved-invoice limit confirmed by the owner: 30 (`PLUS_INVOICE_LIMIT`). [ ] **You**: say what, besides unlimited saved invoices, Pro should include. Prices on the Pricing page and legal text read from `plans.ts`.
- [ ] **You**: legal texts were edited for accounts, saved invoices and the new cookies (version 1.2). The draft banner stays until a solicitor approves (`LEGAL_REVIEWED`).
- [x] Monthly money summary (Plus and Pro): add entries or import a bank-statement CSV (preview first, repeat imports add nothing), this month against last month by category, plain-language alerts, category changes and "transfer" marking (`backend/app/ledger/insights.py`, `importer.py`, `frontend/src/MonthlySummary.tsx`). A running month is compared with the same days of last month. Free sees a made-up example. Tested locally only; not tried in a real browser.
- [x] "Tax you can claim back" checklist (free, stores nothing), built on the Tax-To-Grow refund articles. The Updates page (GOV.UK announcements) already existed.
- [x] Security hardening 2026-12-19 (code, tested locally): download, erase and delete-account need a sign-in from the last 10 minutes and e-mail the member; security events are logged without personal details (`security_log.py`); security alert rules written in `alerts.bicep` (**not deployed**). **The previous CI never ran on GitHub** (folder GitHub ignores, and excluded by `.gitignore`): new workflows are at `.github/workflows/` (tests, PostgreSQL tests, dependency and secret scanning, CodeQL, Dependabot) and are **untested until pushed**. [ ] **Eng**: push, fix the first run, enable branch protection and GitHub secret scanning, deploy `alerts.bicep` to stg then prod, upgrade `vitest`.
- [x] Legal texts bumped to 1.3 for stored income and spending entries. [ ] **You**: solicitor to review that paragraph. [x] Download, erase and delete-account built (`backend/app/accounts/data.py`, Account page): Stripe is cancelled first and nothing is deleted if that fails; payment and consent records stay 6 years. Proven on SQLite; the PostgreSQL test (`test_rls_postgres.py::test_erase_and_delete_account...`) is written but NOT yet run (no Docker/PostgreSQL here): run it with TEST_PG_ADMIN_URL before deploying. [ ] **Eng**: also delete the user in Microsoft Entra (needs Microsoft Graph with an app permission); until then the page tells members to email us for that. [ ] **You**: solicitor to confirm the 14-day backup wording and the 6-year record keeping. [ ] **Eng**: try the import with real CSVs from the banks your customers use (Monzo, Starling, Barclays, Lloyds, NatWest, HSBC, Santander).
- [ ] **Eng**: backup and restore drill, Stripe test-mode run through the real webhook, real-Entra sign-in round trip, browser run of the UI.


Status key: [x] done and verified, [~] built but not yet exercised for real, [ ] open. Owner: **You** or **Eng**.

## Where each environment is (checked 2026-12-18)
| Env | Code | Billing/SMTP | Origin lock | Alerts |
|---|---|---|---|---|
| dev | latest `main` (CI deploys every push) | off | off | none |
| stg | `58b243d` (promoted 2026-12-18, smoke-tested through Front Door; `/docs` off, direct access 403) | off | **enforced** (2026-12-18; verified: via Front Door 200, direct with only the FDID header 403, `/v1/health` open for probes) | availability, 5xx, **latency, restarts, app failures** |
| prod | `58b243d` (promoted 2026-12-18 with owner approval; smoke-tested through Front Door: `/docs` and `/openapi.json` 404, direct access 403, billing closed) | off | **enforced** (2026-12-18; verified: via Front Door 200, direct with only the FDID header 403, wrong secret 403, `/v1/health` open for probes) | availability, 5xx, **latency, restarts, app failures** (the reminder heartbeat is added with `billingLive=true` at go-live) |

## Go-live plan (critical path, in order)
1. [x] **Prod hygiene** done 2026-12-18: prod now runs the hardened image, so the public site no longer exposes `/docs`. **Eng**
2. **Legal gate** (longest lead time, start first): solicitor review, AML answer, complaints/refund procedures, tax professional sign-off, PI quote. Nothing is sold until `LEGAL_REVIEWED = true`. **You**
3. **Email and domain**: doodoc.co.uk to Front Door, SMTP with SPF/DKIM/DMARC. Membership cannot open without email. **You, Eng**
4. **Stripe on stg**: Terms URL, Customer portal settings, 4 sandbox prices, `enable_billing.sh stg`, webhook, test-card run (buy, cancel, yearly renewal with a test clock). **Eng, You supply keys**
5. **Hardening on stg**: `enable_origin_lock.sh stg`, deploy `alerts.bicep` (stg), confirm telemetry rows and alert emails. **Eng**
6. **Go/no-go meeting**: every box above ticked, subscription rules re-checked for commencement (1 January 2027), then `enable_billing.sh prod` with a live key, a small real payment and refund, `enable_origin_lock.sh prod`, `alerts.bicep` with `billingLive=true`. **You approve, Eng runs**
7. **Launch week**: watch alerts, check the reminder job heartbeat, daily look at Stripe and logs; refund and complaint procedures staffed.

## Live today (prod, stg, dev)
- [x] Azure environments, budgets, uptime test + availability/5xx alerts (stg, prod), Front Door with HTTP->HTTPS redirect
- [x] Public web app: tax estimate (2026/27, England/Wales/NI), 9 lessons with tier locking, 4 money tools
- [x] API only reachable through Front Door/WAF on stg and prod (FRONT_DOOR_ID guard)
- [x] Not VAT registered: prices carry no VAT (monitor the GBP 90,000 threshold)

## To take money
- [~] Billing code (Checkout, Portal, webhook, signed cookie) - unit tests use a fake Stripe (121 backend tests pass); on 2026-12-18 the gateway also created real Checkout sessions for all 4 prices against the Stripe test account. Still to do: pay with a test card, webhook on stg. **Eng**
- [ ] Authorise the Stripe sandbox "DooDoc test" for the CLI (`stripe login`, tick the sandbox) or supply a sandbox restricted key. **You**
- [ ] Copy products/prices to the sandbox, run `infrastructure/scripts/enable_billing.sh stg`, add the webhook, pay with test cards end to end. **Eng**
- [x] Launch tiers decided (2026-12-18): Standard + Pro. All four Stripe prices (standard and pro, monthly and yearly) must exist before `enable_billing.sh`. Pro currently adds only 2 advanced lessons, so keep the Pro description on the Pricing page accurate. **You**
- [ ] Live: `enable_billing.sh prod` with a live restricted key, webhook in live mode, a small real payment then refund. **You approve, Eng runs**
- [~] Restoring a membership on a new device/after clearing cookies: email sign-in link is built; still needs SMTP provisioned (e.g. Azure Communication Services) plus SPF/DKIM/DMARC on doodoc.co.uk, and a real send test. Member cookie is now 90 days with sliding renewal. **Eng/You**

## To launch legally
Research and the full requirement map are in `docs/legal/LEGAL_REVIEW_BRIEF.md`. The UK subscription rules (DMCC Act) apply to contracts made from **1 January 2027**, so they apply from the first sale.
- [x] Terms, Privacy, Refunds and Complaints written and published on the site (`frontend/src/legal/`), each with a version; consent, key information and confirmation built into checkout (2026-12-18)
- [x] Notices built: consent confirmation, renewal reminders, yearly cooling-off notice, end-of-contract notice (`backend/app/billing/notices.py`, `reminders.py`)
- [ ] Solicitor reviews the four texts and the checkout flow (questions in section 3 of the brief), then set `LEGAL_REVIEWED = true` in `frontend/src/plans.ts`. **You**
- [ ] Decide whether DooDoc's personalised estimates are "tax advice" needing AML supervision (HMRC or a professional body) before trading. **You / solicitor**
- [x] ICO registration ZC178845 confirmed from the owner's certificate (2026-12-18): Honey-B2024 Ltd, same address as the site, registered 21 June 2026. **Renewal due before 20 June 2027** (set a reminder; fee £52, £47 by direct debit). The PayPal record supplied is a pending hold, not a receipt; the certificate is the proof. **You**
- [ ] Verify the company number 15744305 and registered office on Companies House. **You**
- [x] The ICO certificate names a Data Protection Officer; the privacy notice now gives a DPO contact route (info@doodoc.co.uk with "Data Protection Officer" in the subject, or post), without naming the person. Optional: create a dedicated dpo@ mailbox and swap it in. **You**
- [ ] Written internal procedures for complaints and for refunds (who, how, within 14 days). **You**
- [ ] Tax professional signs off the tax rules and lesson content (rules are `pending`; engine covers sole traders in England/Wales/NI only). **You**
- [ ] Professional indemnity insurance quote. **You**
- [ ] Immediately before launch, re-check that the subscription rules have commenced and read the final guidance again. **You / Eng**

## Stripe and email set-up for the legal flow
- [ ] SMTP provider provisioned (for example Azure Communication Services), SPF/DKIM/DMARC on doodoc.co.uk, one real test of the confirmation email. Membership stays closed until SMTP works. **You, Eng**
- [ ] Stripe Public details: Terms of service URL set, in test and live mode. **You**
- [ ] Stripe Customer portal: allow cancelling the subscription, "cancel at end of period", no mandatory cancellation survey; add the plan switch for Standard/Pro if wanted; return link to the site. **You**
- [ ] Stripe webhook events: `customer.subscription.updated`, `customer.subscription.deleted`, `invoice.paid`, `invoice.payment_failed`. The first three send legal notices. **Eng**
- [ ] Stripe email receipts switched on (Settings, Customer emails). **You**
- [ ] Test end to end on stg with test cards: buy (see consent and confirmation email), end membership (end notice), simulate a yearly renewal with a test clock (reminders, cooling-off notice), refund a renewal cooling-off cancellation by hand. **Eng**
- [~] Reminders run inside the API (`REMINDERS_POLL=0` turns them off). Alerts for `renewal reminders ... FAILED`, `notice email failed` and a 12-hour silence of the reminder job are in `infrastructure/azure/alerts.bicep`; deploy it with `billingLive=true` when billing goes live. **Eng**
- [ ] Do not offer free trials or introductory discounts until the reminder code handles them. **Eng**

## Domain and edge
- [~] doodoc.co.uk (DNS at Fasthosts): the custom domain `www.doodoc.co.uk` is created in the **prod** Front Door (2026-12-18, state Pending). **You** add two records at Fasthosts: TXT `_dnsauth.www` = the token printed by `infrastructure/scripts/enable_custom_domain.sh prod www.doodoc.co.uk` (re-run it to see it again) and CNAME `www` = `ep-doodoc-prod-c5brd7d3d7b2exgw.z03.azurefd.net`. Then **Eng** re-runs the script (binds the domain to the route and the WAF, waits for the certificate) and sets `PUBLIC_BASE_URL=https://www.doodoc.co.uk`. A bare `doodoc.co.uk` cannot be a CNAME: use Fasthosts web/domain forwarding from `doodoc.co.uk` to `https://www.doodoc.co.uk`, or move DNS to Azure DNS (then check that no email records, MX/SPF/DKIM, are lost). After any full Bicep apply export `CUSTOM_DOMAINS=www.doodoc.co.uk`. Do the same for stg only if wanted.
- [x] Member sign-in: passwordless email link (`#/signin`, `POST /v1/billing/signout`). Free tools need no account. Full user accounts (saved data) are a separate project: they need the database wired into the cloud app, Entra External ID or similar, and a privacy-notice update. **Eng**
- [ ] Decide on WAF Premium (GBP 251.63/month per profile, irreversible, needed for managed OWASP rules). Recommended before storing user data. **You**
- [ ] Apply Bicep for prod carefully. It resets the PostgreSQL admin password, and it drops anything set outside Bicep that is not in the template: the billing secrets/env that `enable_billing.sh` wrote, and (unless `ORIGIN_SECRET`/`ORIGIN_LOCK` are exported) the origin lock. Re-run both scripts after any apply. Live settings already match `frontDoorId`. **Eng**
- [~] Origin lock (second secret header from Front Door, so the container address alone cannot skip the WAF): done and verified on **stg and prod** 2026-12-18 with `infrastructure/scripts/enable_origin_lock.sh <env>` (Front Door takes about 15 minutes to propagate the rule). Re-run the script after any full Bicep apply, which would remove it, and to rotate the secret. **Eng**

## Operations
- [x] Hardening (2026-12-18): Stripe calls time out at 5 s with circuit breaker and stale-if-error; failures are logged; API docs off outside `ENVIRONMENT=local`; unset `ENVIRONMENT` fails closed; `no-store` on all `/v1` responses, long cache on hashed assets, gzip; second subscription blocked; dependencies pinned (`requirements.txt`, tests in `requirements-dev.txt`)
- [~] Application telemetry built (azure-monitor-opentelemetry; starts only when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set and not local; health, Stripe-return and restore URLs excluded, outgoing HTTP calls not collected, `token=` and `session_id=` masked in server logs). Alerts added to `alerts.bicep`: slow API, container restarts, Stripe/email/reminder/origin failures, reminder heartbeat. Deploy: `az deployment group create -g rg-doodoc-<env>-uks -f infrastructure/azure/alerts.bicep -p env=<env> contactEmail=... healthUrl=... billingLive=<true|false>`, then check one real telemetry row arrives in Application Insights (Logs, `traces`). Not yet exercised on Azure. **Eng**
- [ ] Build the Docker image once end to end (Docker was not available when the pinned requirements were introduced; tests ran on Python 3.12). **Eng**
- [ ] CI/CD on Azure: run `setup_acr_task.sh` (needs `GITHUB_PAT` in `.env.ci`). **You**
- [ ] Confirm alert emails arrive (check the owner mailbox for the action group confirmation). **You**
- [ ] Database migration job + RLS test on PostgreSQL 16 (only needed once user data is stored). **Eng**
- [ ] Penetration test, accessibility test (WCAG 2.2 AA), restore drill. **Eng/You**
- [ ] HMRC production credentials (not needed for this launch; needed for filing). **You**
