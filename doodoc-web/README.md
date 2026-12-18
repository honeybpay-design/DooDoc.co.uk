# DooDoc.co.uk

UK money and tax web app run by Honey-B2024 Ltd: a public tax estimate for sole traders, short lessons, money tools,
GOV.UK tax updates, and a paid membership (Standard and Pro) with the notices UK subscription law requires.

**Status (2026-12-18):** running on Azure **dev** (deployed automatically from `main`); stg and prod exist but billing is
**not switched on** and the site is **not launched**. Open items before taking money are in
[docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md). The tax rules are marked `pending` until a tax professional signs
them off, and the legal texts carry an "awaiting final legal review" banner until a solicitor has reviewed them
(`LEGAL_REVIEWED` in `frontend/src/plans.ts`).

## What is in it

| Area | What it does | Where |
|---|---|---|
| Tax estimate | 2026/27 income tax and National Insurance for sole traders in **England, Wales and Northern Ireland** (Scottish rates are not covered). `POST /v1/tax/calculate`, rate-limited to 30 requests a minute per IP | `backend/app/tax_engine/`, `frontend/src/Calculator.tsx` |
| Lessons | 9 lessons: 2 free, 5 Standard, 2 Pro (Making Tax Digital for Income Tax, marginal rate). Locked lessons are not sent to lower tiers. Plus the Tax-To-Grow knowledge room | `backend/app/academy/`, `frontend/src/Learn.tsx` |
| Money tools | Tax reserve planner, savings goal, emergency fund, 50/30/20 budget. They run in the browser | `frontend/src/Tools.tsx`, `planners.ts` |
| Invoices | Invoice builder that runs in the browser; nothing typed into it is sent to the server | `frontend/src/Invoices.tsx`, `einvoice.ts` |
| Updates | Polls the GOV.UK feeds for HMRC and HM Treasury (Open Government Licence v3.0) | `backend/app/updates/`, `frontend/src/Updates.tsx` |
| Membership | Stripe Checkout and Customer Portal, signed `doodoc_member` cookie (90 days, sliding), email restore link | `backend/app/billing/`, `backend/app/membership.py`, `frontend/src/Pricing.tsx` |
| Legal notices | Terms, Privacy, Refunds, Complaints pages; key information and express consent at checkout; confirmation, renewal reminder, cooling-off and end-of-contract emails | `frontend/src/legal/`, `backend/app/billing/notices.py`, `reminders.py`, `docs/legal/` |
| Sign in | Passwordless: members get a 20-minute link by email (`#/signin`); `POST /v1/billing/signout` forgets the device. No passwords and no accounts for free use | `frontend/src/SignIn.tsx`, `backend/app/billing/api.py` |
| Ledger (not public) | Tenant-scoped transactions and summary on PostgreSQL with row-level security. Outside `ENVIRONMENT=local` every request is rejected (401) because Entra External ID login is not wired yet | `backend/app/ledger/`, `auth.py`, `models.py`, `backend/migrations/` |

The web app is React 19 + Vite 7 + TypeScript (hash routes such as `#/pricing`); the API is FastAPI and serves the built web
app from the same container.

Folders that exist only as placeholders (`workers/`, `integrations/`, `evaluation/`) hold nothing yet.

## Run it locally

You need Python 3.12 and Node 22.

    # backend
    cd backend
    python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt     # bin/pip on macOS and Linux
    ENVIRONMENT=local python -m uvicorn app.main:app --port 8000

    # frontend (second terminal)
    cd frontend
    npm ci
    npx vite --port 5173                                                           # http://localhost:5173

`ENVIRONMENT=local` is required. Without it the API behaves like production: no API docs, and `DATABASE_URL` must be set.
Billing stays closed (`/v1/billing/status` says `enabled: false`) until Stripe and SMTP are configured.

**With Stripe test-mode billing end to end:** `./scripts/dev_local.sh` starts the backend, the web app, a local mail sink that
prints every email to the terminal, and the Stripe CLI forwarding webhooks. It reads `../hmrc-sandbox-client/.env` (override
with `ENV_FILE=...`), which needs `STRIPE_SECRET_KEY` (a test key; live keys are refused) and `STRIPE_PRICES`. Pay with test
card `4242 4242 4242 4242`, any future date, any CVC.

## Tests

    cd backend && ENVIRONMENT=local python -m pytest -q      # 123 tests; they use a fake Stripe and a fake mailer
    cd frontend && npm test && npx tsc --noEmit              # 50 tests

Nothing in the tests calls Stripe, Azure or a mail server. Real Stripe, SMTP, Front Door and Application Insights behaviour
has not been exercised end to end yet (see the checklist).

## Configuration (environment variables)

| Variable | Purpose |
|---|---|
| `ENVIRONMENT` | `local` for development. Anything else, or unset, is treated as production |
| `DATABASE_URL` | Required outside local. SQLite locally, PostgreSQL on Azure |
| `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICES` | Billing. `STRIPE_PRICES` is JSON with `standard:month`, `standard:year`, `pro:month`, `pro:year` |
| `SESSION_SECRET` | Signs the member cookie |
| `PUBLIC_BASE_URL`, `TERMS_URL` | Checkout return links and the Terms link Checkout makes customers accept |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS` | Email. Membership stays closed without it. `SMTP_STARTTLS=0` is for the local mail sink only |
| `REMINDERS_POLL`, `REMINDERS_POLL_SECONDS` | Renewal reminder worker (`0` turns it off; default every 6 hours) |
| `UPDATES_POLL`, `UPDATES_POLL_SECONDS` | GOV.UK updates worker (`0` turns it off; default 10 minutes, minimum 120 seconds) |
| `FRONT_DOOR_ID` | When set, only requests carrying this `X-Azure-FDID` are served (`/v1/health` stays open) |
| `ORIGIN_SECRET`, `ORIGIN_LOCK` | Second guard: `off` (no secret), `report`, or `enforce` (default when a secret is set) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Turns on telemetry (not when `ENVIRONMENT=local`) |

`python -m app.billing.reminders --once --dry-run` shows which renewal reminders would go out.
`python -m app.updates.worker --once` prints the latest GOV.UK announcements.

## Behaviour worth knowing

- **Fails closed.** Unset `ENVIRONMENT`, missing `DATABASE_URL` or an unconfigured identity provider stop requests rather than
  weakening security. API docs and OpenAPI are off outside local.
- **Caching.** `/v1/*` answers `no-store`; hashed files in `/assets/` are cached for a year; everything else must revalidate.
- **Stripe outage.** Calls time out at 5 seconds, a circuit breaker pauses lookups for 30 seconds, and the last known tier is
  served for up to 6 hours, so a Stripe problem does not lock members out.
- **Telemetry** (`app/telemetry.py`): off unless the connection string is set and the environment is not local. `/v1/health`,
  `/v1/billing/success` and `/v1/billing/restore` are not recorded, outgoing calls (Stripe, GOV.UK) are not collected, and
  `token=` / `session_id=` values are masked in the server's access logs (`app/logsafe.py`). Log lines carry no email addresses.
- **Origin lock** (`app/origin.py`): Front Door adds a secret `X-Origin-Verify` header, because the Front Door id alone is not
  secret. `report` never blocks and answers `X-Origin-Check: ok|missing|bad`; `enforce` answers 403 without a matching header.
- **Cookie.** The single cookie `doodoc_member` is strictly necessary for membership, so there is no consent banner.

## Deploying (Azure, UK South)

Three environments (`dev`, `stg`, `prod`), each with its own resource group `rg-doodoc-<env>-uks`.

- **CI:** an ACR Task (`pipelines/acr-task.yaml`, created by `infrastructure/scripts/setup_acr_task.sh`) runs on every push
  to `main`: tests, image build, push, deploy to **dev**. stg and prod are promoted by hand with
  `infrastructure/scripts/deploy_api.sh stg|prod <tag>`. `pipelines/azure-pipelines.yml` is an alternative with approval gates;
  it is not in use.
- **Infrastructure:** `infrastructure/azure/` (`main.bicep`, `modules/`, `environments/*.bicepparam`): network, Key Vault,
  PostgreSQL, Container Apps, Front Door with WAF (Standard), Application Insights and more. `alerts.bicep` and `budgets.bicep`
  are deployed separately. A full Bicep apply **resets the PostgreSQL admin password** and drops settings that the scripts
  below set outside Bicep, so read the what-if first and re-run the scripts afterwards. See [INSTALL.md](../INSTALL.md).
- **Switching things on** (each needs your own credentials; none runs by itself):
  - `infrastructure/scripts/enable_billing.sh <env>`: stores Stripe and SMTP secrets in Key Vault and wires the API
  - `infrastructure/scripts/enable_custom_domain.sh <env> <host>`: custom host name with a managed certificate, bound to the route and the WAF (prints the DNS records to add; run again once they exist)
  - `infrastructure/scripts/enable_origin_lock.sh <env>`: report mode, waits for proof, then enforce, with automatic rollback
  - `infrastructure/azure/alerts.bicep`: availability, 5xx, slow API, restarts, billing/email/origin failures, and
    (`billingLive=true`) a heartbeat for the reminder job

The image is built from `backend/Dockerfile` with `doodoc-web/` as the build context (web app and API ship together) on
Python 3.12. `backend/requirements.txt` is the fully pinned runtime set; `requirements-dev.txt` adds the test tools.

## Database

Schema in `backend/app/models.py`; Alembic migrations in `backend/migrations` (`0002` adds PostgreSQL row-level security, which
still needs verifying on a real PostgreSQL 16 instance).

    cd backend && DATABASE_URL=sqlite:///local.db alembic upgrade head

## More documents

- [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md): what is done, what is open, and who owns it
- [docs/legal/README.md](docs/legal/README.md) and [docs/legal/LEGAL_REVIEW_BRIEF.md](docs/legal/LEGAL_REVIEW_BRIEF.md): how the legal texts are built, the requirement map and the questions for a solicitor
- [../INSTALL.md](../INSTALL.md): environment setup and Azure notes
- [../hmrc-sandbox-client/README.md](../hmrc-sandbox-client/README.md): HMRC sandbox client (not used by the public site)
