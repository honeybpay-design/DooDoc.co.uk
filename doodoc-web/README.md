# DooDoc.co.uk

UK money and tax web service for sole traders, run by **Honey-B2024 Ltd**. Free tax estimate and tools, short lessons, a free
knowledge room, GOV.UK tax updates, and a paid membership (Plus and Pro) with saved invoices, a monthly income and spending
summary, and the notices UK subscription law requires.

> **Status (2026-12-19): not launched.** Code is feature-complete for the accounts, membership, saved invoices, monthly summary and
> data-rights build, and passes its tests locally (backend 218 passed and 5 skipped, frontend 91 passed). **Several things have never
> been exercised for real** (a real Microsoft Entra sign-in, a real PostgreSQL run of the row-level-security tests, the frontend,
> PostgreSQL and scanning steps in the Azure pipeline, a Stripe test-mode purchase through the real webhook, a backup restore). Section 11 lists every one honestly. Open items
> and owners: [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md). Nothing is sold until a solicitor has approved the legal texts
> (`LEGAL_REVIEWED` in `frontend/src/plans.ts`) and a tax professional has signed off the rules.

## Contents

1. [What it does](#1-what-it-does)
2. [Architecture](#2-architecture)
3. [Plans and what each one includes](#3-plans-and-what-each-one-includes)
4. [Security model](#4-security-model)
5. [Data, privacy and customer rights](#5-data-privacy-and-customer-rights)
6. [API](#6-api)
7. [Run it locally](#7-run-it-locally)
8. [Configuration](#8-configuration)
9. [Testing](#9-testing)
10. [Build, release and operations](#10-build-release-and-operations)
11. [The production standard: gate and current status](#11-the-production-standard-gate-and-current-status)
12. [Governance documents](#12-governance-documents)
13. [Working on the code](#13-working-on-the-code)
14. [Known limitations](#14-known-limitations)

## 1. What it does

| Area | What it does | Where |
|---|---|---|
| Tax estimate | 2026/27 Income Tax and National Insurance for sole traders in **England, Wales and Northern Ireland** (Scotland is not covered). Stateless: nothing typed is stored. Rate-limited to 30 requests a minute per IP | `backend/app/tax_engine/`, `frontend/src/Calculator.tsx` |
| Lessons | 9 lessons: 2 free, 7 for members. The server withholds a locked lesson's content | `backend/app/academy/`, `frontend/src/Learn.tsx` |
| Tax-To-Grow | Free knowledge room: plain-English UK tax and refund rights, each article with GOV.UK sources and a "last checked" date | `backend/app/academy/tax_to_grow.py` |
| Tax you can claim back | Free checklist ("does any of this sound like you?") pointing to the refund articles and GOV.UK. Stores nothing | `frontend/src/TaxBack.tsx` |
| Money tools | Tax reserve, savings goal, emergency fund, budget. Run in the browser | `frontend/src/Tools.tsx`, `planners.ts` |
| Invoices | Builder with print, PDF and e-invoice XML. Runs in the browser; members can **save** invoices (30 on Plus, unlimited on Pro) | `frontend/src/Invoices.tsx`, `backend/app/invoices/` |
| Money summary (members) | Add income and spending or import a bank-statement CSV; this month against last month by category with plain-language alerts; the same days of last month are used while a month is still running | `backend/app/ledger/`, `frontend/src/MonthlySummary.tsx` |
| Updates | GOV.UK announcements from HMRC and HM Treasury (Open Government Licence v3.0), refreshed automatically | `backend/app/updates/`, `frontend/src/Updates.tsx` |
| Accounts | Sign-in with Microsoft Entra External ID; a personal workspace per member; no passwords held by us | `backend/app/accounts/`, `frontend/src/SignIn.tsx`, `Account.tsx` |
| Membership | Stripe Checkout and Customer Portal; subscription state stored server-side; legal notices and reminders | `backend/app/billing/`, `frontend/src/Pricing.tsx` |
| Your data | Download everything, erase your entries, delete your account | `backend/app/accounts/data.py`, `frontend/src/DataControls.tsx` |
| Legal | Terms, Privacy, Refunds, Complaints, Accessibility; key information and express consent at checkout | `frontend/src/legal/`, `docs/legal/` |

The web app is React 19, Vite 7 and TypeScript with hash routes (`#/pricing`). The API is FastAPI and serves the built web app from the
same container.

## 2. Architecture

```
 Browser
   |  HTTPS (TLS 1.2+, HSTS)
   v
 Azure Front Door + WAF (rate limit, managed rules)        <- custom domain, managed certificate
   |  adds secret header X-Origin-Verify (origin lock)
   v
 Azure Container Apps: one container = FastAPI API + built web app
   |            |             |                 |
   |            |             |                 +--> Stripe (Checkout, Portal, webhooks in)
   |            |             +--------------------> Microsoft Entra External ID (OIDC sign-in)
   |            +----------------------------------> SMTP provider (billing notices, security notices)
   v
 Azure Database for PostgreSQL 16 (private endpoint, no public access)
   - the API connects as a NON-superuser role, so row-level security applies
 Azure Key Vault (secrets, via managed identity)          Azure Monitor / Application Insights (telemetry, alerts)
 Blob Storage 'documents' (private; not used yet)         GOV.UK Atom feeds (outbound only, no customer data)
```

- **Region:** UK South. **Environments:** `dev`, `stg`, `prod`, each with its own resource group (`rg-doodoc-<env>-uks`).
- **Infrastructure as code:** `infrastructure/azure/` (Bicep). Azure AI resources are provisioned for a future document-reading
  feature; **no application code calls them today**.
- **Tenancy:** every member has one workspace (`organisations` table). Every tenant table has a `tenant_id`, and PostgreSQL row-level
  security (deny by default) filters it again below the application.

## 3. Plans and what each one includes

Names and prices are set by the owner in `frontend/src/plans.ts` and must equal the Stripe prices (`STRIPE_PRICES`). The internal
key for Plus is `standard`. The server enforces everything below (`backend/app/entitlements.py`); the browser only displays it.

| | Free | Plus (£7 a month or £70 a year) | Pro (£14 a month or £140 a year) |
|---|---|---|---|
| Tax estimate, money tools, Tax-To-Grow, tax-back checklist, invoice builder (print, PDF, XML) | yes | yes | yes |
| Lessons | 2 | all 9 | all 9 |
| Saved invoices | no | up to 30 | unlimited |
| Monthly money summary, bank-statement import | example only | yes | yes |

**Open decision:** Pro currently adds only unlimited saved invoices. What else Pro should include is the owner's call
(`docs/LAUNCH_CHECKLIST.md`). Access follows the stored Stripe subscription: active or trialing gives the plan; a failed payment keeps
it until the end of the paid period; a cancelled membership keeps it until the end of the paid period; anything else is Free. A lapsed
member can still read, download and delete their own data.

## 4. Security model

Principles: **deny by default, fail closed, least privilege, the server decides.** The detailed rules are the internal standards in
[docs/standards/](docs/standards/).

**Sign-in and sessions** (`backend/app/accounts/`)
- OpenID Connect authorization code flow with PKCE, `state` and `nonce`; the ID token is verified against the provider's published keys
  (signature, issuer, audience, expiry, nonce). We never see or store a password.
- A session is a random 256-bit token in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie; only its SHA-256 is stored. Sliding 30-day
  expiry. A new sign-in replaces the browser's old session.
- Download, erase and account deletion need a sign-in from the **last 10 minutes**; the page sends the member to sign in again with
  the provider told to ask for the password. The member is e-mailed after each of those actions.
- `X-Dev-Tenant` (a local development shortcut) is honoured only when `ENVIRONMENT=local`; unset or misspelled values fail closed.

**Data isolation**
- Application queries filter by workspace and PostgreSQL row-level security enforces it again (`backend/migrations/0002`, `0003`). The
  API connects as a non-superuser role that is neither owner nor `BYPASSRLS`. Owner credentials are used only by the one-off migration
  job (`python -m app.migrate`).

**Web and API hardening** (`backend/app/main.py`)
- Strict Content-Security-Policy (`script-src 'self'`, `frame-ancestors 'none'`, `form-action 'self'`), `X-Content-Type-Options`,
  `Referrer-Policy: no-referrer`, HSTS, `Permissions-Policy`. `/v1/*` is `Cache-Control: no-store`.
- CSRF: state-changing requests with the session cookie are refused unless the `Origin` is our own site.
- Origin lock: Front Door adds a secret header and the API refuses traffic without it (`backend/app/origin.py`). The Front Door id
  guard (`FRONT_DOOR_ID`) is a second check. API docs and OpenAPI are off outside local development.
- Inputs are size-limited and validated (Pydantic); SQL goes through SQLAlchemy; bank-statement text is cleaned; spreadsheet exports
  neutralise formula cells; outbound feed fetching is allow-listed to GOV.UK.
- Rate limits on sign-in, billing, data actions and the estimate (per replica).

**Payments:** Stripe-hosted Checkout, so card details never reach our servers. Webhooks are verified by signature, de-duplicated by
event id, protected against out-of-order delivery, and limited to our own price ids.

**Secrets:** Azure Key Vault and container-app secret references; none in the repository. Secrets in URLs are masked in logs
(`backend/app/logsafe.py`).

**Security events and alerts:** the API writes one line per event, `SECURITY event=<name> key=value` (`backend/app/security_log.py`),
with values reduced to a safe alphabet so no personal data or free text can enter. Alert rules in `infrastructure/azure/alerts.bicep`
count failed sign-ins, rejected sessions and rate-limit hits, and bursts of downloads or erasures.

## 5. Data, privacy and customer rights

| Class | Examples | Notes |
|---|---|---|
| Public | Lessons, articles, legal texts | |
| Personal | E-mail address, account id | Never in logs or tests |
| Confidential financial | Income and spending entries, saved invoices (client details, any bank details typed in) | Tenant-isolated; encrypted in transit; platform encryption at rest |
| Payment and consent records | Stripe ids, consent time, terms version | Kept 6 years (tax and consumer law) |
| Secrets | Keys, tokens | Key Vault |

**Retention:** customer content until the member erases it or deletes the account (then deleted at once, and gone from backups when they
expire: 14 days in prod, 7 in dev and stg); payment and consent records 6 years; logs up to 90 days; messages 2 years after closing.
Source of the public promise: `frontend/src/legal/privacy.md`.

**Rights, self-service on the Account page, on any plan:** download everything (JSON) or income and spending (spreadsheet); erase
income, spending and invoices; delete the account (the paid membership is cancelled with Stripe first, and nothing is deleted if that
fails, so a deleted account can never keep being charged). Payment and consent records stay and contain no financial content.
**Not automatic yet:** removing the member's identity record at Microsoft Entra (needs the Microsoft Graph); the page tells members to
e-mail us for that.

## 6. API

All paths are under `/v1`. "Member" means a signed-in session; "Plus" means Plus or Pro.

| Method and path | Who | What |
|---|---|---|
| `GET /health` | anyone | Liveness (open to platform probes) |
| `POST /tax/calculate` | anyone | Stateless tax estimate |
| `GET /academy/lessons`, `GET /academy/lessons/{slug}` | anyone | Lesson list and content; locked content gives 402 |
| `GET /updates` | anyone | GOV.UK announcements |
| `GET /auth/status` | anyone | Never 401: who you are and your plan, for the pages |
| `GET /auth/login`, `GET /auth/callback`, `POST /auth/logout` | anyone | Sign-in flow (`?reauth=1` forces a fresh password check) |
| `GET /account` | member | Plan, renewal date, saved-invoice count |
| `GET /account/export`, `GET /account/export/transactions.csv` | member, signed in within 10 min | Downloads |
| `GET /account/recent-sign-in` | member | Whether the 10-minute window is open |
| `POST /account/erase`, `POST /account/delete` | member, signed in within 10 min | Body `{"confirm":"DELETE"}` |
| `POST /billing/checkout`, `GET /billing/success`, `POST /billing/portal`, `GET /billing/status` | member / anyone | Stripe flow |
| `POST /webhooks/stripe` | Stripe (signed) | Subscription state |
| `GET,POST /invoices`, `GET,PUT,DELETE /invoices/{id}`, `PATCH /invoices/{id}/status` | member; writes need Plus | Saved invoices |
| `POST /transactions`, `POST /transactions/import`, `GET /financial/monthly` | Plus | Record, import (`dry_run` previews), monthly summary |
| `GET /transactions`, `GET /financial/summary` | member | Read your own entries and totals |

Interactive docs exist only with `ENVIRONMENT=local` (at `/docs`).

## 7. Run it locally

You need Python 3.12 and Node 22.

    # backend
    cd backend
    python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt     # bin/pip on macOS and Linux
    ENVIRONMENT=local python -m uvicorn app.main:app --port 8000

    # frontend (second terminal)
    cd frontend
    npm ci
    npx vite --port 5173                                                           # http://localhost:5173

`ENVIRONMENT=local` is required: without it the API behaves like production (no docs, `DATABASE_URL` required). SQLite is used
locally. Sign-in, membership and e-mail stay closed until their settings exist (section 8).

**End to end with Stripe test mode:** `./scripts/dev_local.sh` starts the backend, the web app, a local mail sink that prints every
e-mail, and the Stripe CLI forwarding webhooks. It reads `../hmrc-sandbox-client/.env` (override with `ENV_FILE=...`), which needs a Stripe
**test** key (live keys are refused) and `STRIPE_PRICES`. Test card `4242 4242 4242 4242`, any future date, any CVC. Real sign-in
needs an Entra External ID tenant (see `infrastructure/scripts/enable_accounts.sh`); local tests use a fake identity provider.

Database migrations: `cd backend && DATABASE_URL=sqlite:///local.db alembic upgrade head`.

## 8. Configuration

Everything comes from environment variables. In Azure, secrets are Key Vault references.

| Variable | Purpose |
|---|---|
| `ENVIRONMENT` | `local` for development; anything else or unset is production behaviour |
| `DATABASE_URL`, or `POSTGRES_HOST` + `POSTGRES_PASSWORD` (+ `POSTGRES_USER`, `POSTGRES_DB`) | Database. Required outside local. The API's role must **not** be a superuser |
| `APP_DB_USER`, `APP_DB_PASSWORD`, `POSTGRES_ADMIN_USER`, `POSTGRES_ADMIN_PASSWORD` | Used only by `python -m app.migrate` |
| `OIDC_AUTHORITY`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, `SESSION_SECRET` | Entra External ID sign-in. Sign-in stays off unless all are set. `SESSION_SECRET` signs the short-lived sign-in state cookie |
| `PUBLIC_ORIGIN` (older name `PUBLIC_BASE_URL`) | The public site address; used for redirects and the CSRF origin check |
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICES`, `TERMS_URL` | Billing. `STRIPE_PRICES` is JSON with `standard:month`, `standard:year`, `pro:month`, `pro:year` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS` | E-mail (billing and security notices). Membership stays closed without it. `SMTP_STARTTLS=0` is for the local mail sink only |
| `REMINDERS_POLL`, `REMINDERS_POLL_SECONDS` | Renewal-reminder worker (`0` turns it off; default every 6 hours) |
| `UPDATES_POLL`, `UPDATES_POLL_SECONDS` | GOV.UK updates worker (`0` off; default 10 minutes, minimum 120 s) |
| `FRONT_DOOR_ID` | When set, only requests carrying this `X-Azure-FDID` are served (`/v1/health` stays open) |
| `ORIGIN_SECRET`, `ORIGIN_LOCK` | Origin lock: `off`, `report` (never blocks), `enforce` (default when a secret is set) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Turns telemetry on (not when `ENVIRONMENT=local`) |

Useful one-offs: `python -m app.billing.reminders --once --dry-run`, `python -m app.updates.worker --once`.

## 9. Testing

    cd backend  && ENVIRONMENT=local python -m pytest -q                 # 218 passed, 5 skipped (last run 2026-12-19)
    cd frontend && npm test && npx tsc --noEmit                          # 91 tests

- Tests use a fake Stripe, a fake mailer, a fake identity provider (including a real local HTTP one) and throwaway SQLite databases with
  made-up data. Nothing calls Stripe, Azure or a mail server.
- **PostgreSQL tests** (`tests/test_rls_postgres.py`, `tests/test_migrate_postgres.py`) prove row-level security, the migrations and
  the delete-account order on a real database. They are **skipped unless `TEST_PG_ADMIN_URL` points at a throwaway PostgreSQL superuser
  connection**, for example `postgresql+psycopg://postgres:postgres@localhost:5432/postgres`. SQLite has neither row-level security nor
  enforced foreign keys, so these tests are the only proof of those. **They have not been run on a real database in the latest
  environment.** CI runs them against `postgres:16` (see below).
- Not covered by any automated test: a real Entra tenant, a real Stripe webhook, a real mail server, Front Door and the WAF, and the
  UI in a real browser.

## 10. Build, release and operations

### Continuous integration: Azure only

**Rule: GitHub stores the code and nothing else.** No GitHub Actions, no Dependabot, no other service that runs on GitHub's
resources. Every build, test and scan runs in Azure. (On 2026-12-19 workflows were added to `.github/` by mistake and removed
again within the hour; `.gitignore` excludes `.github/` so they cannot come back by accident.)

| Check | Where it runs | Status |
|---|---|---|
| Backend tests (`pytest`) | ACR Task `pipelines/acr-task.yaml`, step `test`, on every commit to `main` | **Running** |
| Frontend `tsc`, tests, build | not automated | **Gap:** run locally before pushing; to add as an ACR Task step |
| PostgreSQL tests (row-level security, migrations, delete-account order) | not automated | **Gap:** run against a throwaway Azure PostgreSQL or a container in Azure (`TEST_PG_ADMIN_URL`); never run so far |
| `az bicep build` of the infrastructure files | not automated | **Gap:** run locally; to add as an ACR Task step |
| Dependency audit (`pip-audit`, `npm audit`) | not automated | **Gap:** run locally (clean for shipped packages on 2026-12-19) |
| Secret scan of the history | not automated | **Gap:** run `gitleaks` locally or as an ACR Task step |
| Container image scan | not automated | **Gap:** Microsoft Defender for Containers in Azure is the candidate |

### Release path

1. **Merge to `main`.** An Azure Container Registry Task (`pipelines/acr-task.yaml`, created by
   `infrastructure/scripts/setup_acr_task.sh`) runs the backend tests, builds the image, pushes it, and **deploys it to dev**
   (`pipelines/ci-deploy-dev.sh`), then checks `/v1/health`.
2. **Promote** the exact tested image to staging and production by hand:
   `infrastructure/scripts/deploy_api.sh stg <tag>` then `... prod <tag>`. Production needs an explicit tag that already exists.
3. **Database changes** are not part of the deploy. Run the one-off migration job (`python -m app.migrate`, inside the private network,
   as the database owner) before the new image needs the tables. Migrations must work with both the old and the new code for one
   release.
4. **Roll back** by redeploying the previous tag.

### Switching things on (each needs your own credentials; none runs by itself)

| Script | Does |
|---|---|
| `infrastructure/scripts/enable_accounts.sh <env>` | Wires Entra sign-in and the low-privilege database role. **Written, never run.** Needs the Entra customer tenant, user flow `SignUp_SignIn` and web app registration (redirect URI `<PUBLIC_ORIGIN>/v1/auth/callback`) |
| `infrastructure/scripts/enable_billing.sh <env>` | Stores Stripe and SMTP secrets in Key Vault and wires the API |
| `infrastructure/scripts/enable_custom_domain.sh <env> <host>` | Custom host name with a managed certificate, bound to the route and the WAF |
| `infrastructure/scripts/enable_origin_lock.sh <env>` | Origin lock in report mode, waits for proof, then enforce, with automatic rollback |
| `infrastructure/azure/alerts.bicep` | Availability, 5xx, latency, restart, failure and **security** alerts; `billingLive=true` adds the reminder heartbeat |

A full Bicep apply **resets the PostgreSQL admin password** and drops settings that the scripts above set outside Bicep: read the
what-if first and re-run the scripts afterwards. See [../INSTALL.md](../INSTALL.md).

### Operations

- **Monitoring:** Application Insights and Log Analytics (30 days in dev and stg, 90 in prod); health test every 5 minutes from three
  locations; alerts go to the owner's address. Logs carry no e-mail addresses or tokens.
- **Backups:** managed PostgreSQL backups, 7 days (dev, stg) and 14 days (prod), not geo-redundant; blob and Key Vault soft delete. **A
  restore has never been drilled and recovery targets are not set.**
- **Stripe outage:** calls time out at 5 seconds, a circuit breaker pauses lookups for 30 seconds and the last known plan is used for up
  to 6 hours, so a Stripe problem does not lock members out.
- **Incidents:** [docs/standards/DOO-SEC-005-incident-management.md](docs/standards/DOO-SEC-005-incident-management.md). A personal
  data breach is reported to the ICO within 72 hours of becoming aware, unless it is unlikely to risk people's rights.

## 11. The production standard: gate and current status

A production launch means **every line below is Met**. Status is what the repository and the last checks show, not what is intended.
"Unverified" means it lives outside the repository (Azure portal, Entra, GitHub settings, company records) and must be confirmed by a
person with access.

| # | Requirement | Status |
|---|---|---|
| **Security** | | |
| S1 | Customer data isolated per workspace in the application and by row-level security | **Code met.** Proven on SQLite only; real PostgreSQL run **pending** (run it in Azure: see section 10) |
| S2 | Sign-in through the identity provider with PKCE, state, nonce, verified token; sessions hashed server-side | **Met in code and tests** against a local HTTP provider. **Not yet tried against a real Entra tenant** |
| S3 | MFA on every administrator account (Azure, Entra, GitHub, Stripe, registrar, e-mail) and offered to customers | **Unverified** |
| S4 | Sensitive actions (download, erase, delete) need a fresh sign-in and notify the member | **Met in code and tests** |
| S5 | Origin lock enforced; API reachable only through Front Door and the WAF | **Met on stg and prod** (verified 2026-12-18); dev is open by design |
| S6 | No secrets in the repository; secrets in Key Vault | **Met** (history scan is run by hand; not automated) |
| S7 | Security events logged without personal data; alerts on failed sign-ins, rejected sessions, bulk data actions | **Code met.** Alert rules **written, not deployed** |
| S8 | Dependency, secret and static-analysis scanning, run in Azure; known critical issues fixed | **Partly done by hand, not automated.** Local scan: shipped packages clean; the `vitest` test tool has 3 findings (upgrade pending) |
| S9 | Independent penetration test, findings fixed | **Not done** |
| S10 | Bank details typed into invoices stored encrypted at field level, or not stored | **Open decision** (stored as plain text in the database today) |
| **Reliability** | | |
| R1 | Backup restore drilled; recovery targets (RPO, RTO) set and met | **Not done** |
| R2 | Availability, 5xx, latency and restart alerts on stg and prod | **Met** (deployed 2026-12-18) |
| R3 | Rollback by redeploying the previous image tag | **Met** (`deploy_api.sh`) |
| R4 | Migrations proven on a real PostgreSQL 16, including the low-privilege role | **Written, not run here** (`tests/test_migrate_postgres.py`) |
| **Data protection and legal** | | |
| L1 | Privacy text matches what is stored; customer can download, erase and delete | **Met in code** (privacy version 1.3). Solicitor review **pending** |
| L2 | Microsoft Entra identity removed when an account is deleted | **Not automatic** (e-mail request) |
| L3 | Record of processing and a DPIA for the money summary | **Not done** |
| L4 | Solicitor approval of Terms, Privacy, Refunds, Complaints and checkout; `LEGAL_REVIEWED = true` | **Not done** |
| L5 | Tax professional signs off the tax rules and lesson content | **Not done** (rules are `pending`) |
| L6 | Consent, key information and notices for subscriptions (DMCC Act 2024, from 1 January 2027) | **Built and unit-tested.** Not yet reviewed by a solicitor |
| **Quality and operations** | | |
| Q1 | Automated tests pass in Azure (ACR Task); PostgreSQL tests pass | Backend tests **met** (ACR Task). PostgreSQL tests **never run** |
| Q2 | Stripe test-mode purchase, cancellation and renewal through the real webhook | **Not done** |
| Q3 | Real e-mail delivery with SPF, DKIM and DMARC | **Not done** (no SMTP provider named) |
| Q4 | UI checked in real browsers and on phones, with an accessibility check | **Not done** |
| Q5 | Branch protection on `main` (block force-push and deletion; pull requests once there is a second engineer). GitHub is used for code only | **Unverified** (not set up) |
| Q6 | Runbooks for deploy, rollback, restore and secret rotation; incident contact list | **Not written** |

## 12. Governance documents

| Document | Purpose |
|---|---|
| [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md) | What is done, what is open and who owns it |
| [docs/standards/](docs/standards/README.md) | Internal standards DOO-SEC-001 to 008 (policy, access, development, data, incidents, suppliers, backup, devices). **Drafts until the director approves them** |
| [docs/compliance/AUDIT_READINESS.md](docs/compliance/AUDIT_READINESS.md) | Which certificates apply (CE marking does not), a realistic route to ISO/IEC 27001 and Cyber Essentials, the Annex A control map and the answers to likely audit questions |
| [docs/legal/README.md](docs/legal/README.md), [docs/legal/LEGAL_REVIEW_BRIEF.md](docs/legal/LEGAL_REVIEW_BRIEF.md), [docs/legal/INTERNAL_PROCEDURES.md](docs/legal/INTERNAL_PROCEDURES.md) | How the legal texts are built, the questions for a solicitor, complaints, refunds, privacy requests and breach procedures |
| [../INSTALL.md](../INSTALL.md) | Environment set-up and Azure notes |
| [../hmrc-sandbox-client/README.md](../hmrc-sandbox-client/README.md) | HMRC sandbox client (not used by the public site) |

## 13. Working on the code

The rules are in [docs/standards/DOO-SEC-003-secure-development-and-change.md](docs/standards/DOO-SEC-003-secure-development-and-change.md).
In short:

- Change through a pull request that passes CI; a second person reviews (or the compensating controls in the standard apply).
- Add tests; a bug fix has a test that failed before. Use made-up data only, never customer data.
- Access and money checks happen on the server. Anything that cannot be verified fails closed.
- Anything new that stores personal data updates `privacy.md`, the data standard and the legal version in **both**
  `frontend/src/plans.ts` and `backend/app/billing/notices.py` (a test checks they match).
- Never commit secrets. Local `.env` files hold test keys only and are git-ignored.
- Code written with an AI assistant is still the author's responsibility: read it, test it, and never give the assistant customer data
  or secrets.

## 14. Known limitations

- Tax estimate covers England, Wales and Northern Ireland only; Scottish rates are not included.
- The tax rules are marked `pending` until a tax professional signs them off. All content is general information, not tax advice.
- The money summary reads only what the member adds or imports. There is no bank connection. Categories are suggestions and can be
  changed. Bank CSV layouts vary: the reader handles common ones and reports lines it cannot read; it has not been tried on real exports
  from each bank.
- Receipt and document upload is **not built**. The database tables and the private storage container exist; there is no upload code,
  scanning or reading.
- Rate limits are in memory per replica: a brake on abuse, not an exact quota.
- Pro's extra value over Plus is undecided.
- The folders `workers/`, `integrations/` and `evaluation/` are placeholders.
