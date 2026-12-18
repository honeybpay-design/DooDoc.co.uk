# Launch checklist (updated 2026-12-18)

Status key: [x] done and verified, [~] built but not yet exercised for real, [ ] open. Owner: **You** or **Eng**.

## Live today (prod, stg, dev)
- [x] Azure environments, budgets, uptime test + availability/5xx alerts (stg, prod), Front Door with HTTP->HTTPS redirect
- [x] Public web app: tax estimate (2026/27, England/Wales/NI), 9 lessons with tier locking, 4 money tools
- [x] API only reachable through Front Door/WAF on stg and prod (FRONT_DOOR_ID guard)
- [x] Not VAT registered: prices carry no VAT (monitor the GBP 90,000 threshold)

## To take money
- [~] Billing code (Checkout, Portal, webhook, signed cookie) - tested with a fake Stripe only. **Eng**
- [ ] Authorise the Stripe sandbox "DooDoc test" for the CLI (`stripe login`, tick the sandbox) or supply a sandbox restricted key. **You**
- [ ] Copy products/prices to the sandbox, run `infrastructure/scripts/enable_billing.sh stg`, add the webhook, pay with test cards end to end. **Eng**
- [ ] Decide launch tiers: Standard only (recommended) or Standard + Pro. Pro currently adds only 2 advanced lessons. **You**
- [ ] Live: `enable_billing.sh prod` with a live restricted key, webhook in live mode, a small real payment then refund. **You approve, Eng runs**
- [ ] Restoring a membership on a new device/after clearing cookies (needs email sign-in link). **Eng**

## To launch legally
- [ ] Company details, support email, complaints process in the legal drafts (`docs/legal`). **You**
- [ ] Solicitor review of Terms, Privacy Notice, Refund policy; then publish them on the site and link them in Stripe Checkout (`TERMS_URL`). **You**
- [ ] ICO registration and data protection fee. **You**
- [ ] Tax professional signs off the tax rules and lesson content (rules are `pending`; engine covers sole traders in England/Wales/NI only). **You**
- [ ] Professional indemnity insurance quote. **You**

## Domain and edge
- [ ] Register/point doodoc.co.uk (DNS to Front Door, custom domain + managed certificate), then set `PUBLIC_BASE_URL`. **You (DNS), Eng**
- [ ] Decide on WAF Premium (GBP 251.63/month per profile, irreversible, needed for managed OWASP rules). Recommended before storing user data. **You**
- [ ] Apply Bicep for prod carefully (resets the PostgreSQL admin password). Live settings already match `frontDoorId`. **Eng**

## Operations
- [ ] CI/CD on Azure: run `setup_acr_task.sh` (needs `GITHUB_PAT` in `.env.ci`). **You**
- [ ] Confirm alert emails arrive (check the owner mailbox for the action group confirmation). **You**
- [ ] Database migration job + RLS test on PostgreSQL 16 (only needed once user data is stored). **Eng**
- [ ] Penetration test, accessibility test (WCAG 2.2 AA), restore drill. **Eng/You**
- [ ] HMRC production credentials (not needed for this launch; needed for filing). **You**
