# DooDoc.co.uk (design-baseline scaffold)
Scaffold from Production Blueprint v2027.1. Not production-ready; rules are illustrative and need expert approval.

    cd backend && pip install -r requirements-dev.txt && ENVIRONMENT=local pytest -q
    ENVIRONMENT=local uvicorn app.main:app --reload

## Database (P1 foundation)
Schema: `backend/app/models.py` (blueprint section 20, first slice). Migrations: `backend/migrations` (Alembic).

    cd backend && DATABASE_URL=sqlite:///local.db alembic upgrade head     # local
    DATABASE_URL=postgresql+psycopg://... alembic upgrade head            # Azure (run from a host that can reach the private endpoint)

`0002` enables PostgreSQL row-level security (needs verification against a real PostgreSQL 16 instance).
Outside `ENVIRONMENT=local` the API rejects all requests until Entra External ID token validation is wired.

## Run everything locally (with Stripe test-mode billing)

    ./scripts/dev_local.sh      # backend :8000, web app :5173, Stripe CLI forwarding webhooks

Reads secrets from `../hmrc-sandbox-client/.env` (override with `ENV_FILE=...`); needs `STRIPE_SECRET_KEY` (test key) and
`STRIPE_PRICES`. Refuses a live key. Pay with test card `4242 4242 4242 4242`, any future date, any CVC.

## GOV.UK updates worker

`backend/app/updates/` polls the GOV.UK news feeds for HMRC and HM Treasury (default every 10 minutes, `UPDATES_POLL_SECONDS`,
minimum 120; `UPDATES_POLL=0` turns it off). It starts with the API, so new announcements appear on the Updates page without a
deploy, and the page re-checks by itself. Run it alone with `python -m app.updates.worker` (`--once` prints the latest and exits).
Content is licensed under the Open Government Licence v3.0 and the page shows that notice.

## Membership notices and reminders (UK subscription rules)

`backend/app/billing/notices.py` builds the legally required emails; `api.py` sends the confirmation (after payment) and, from
Stripe webhooks, the end-of-contract and yearly cooling-off notices; `reminders.py` sends renewal reminders from inside the API
process (`REMINDERS_POLL=0` turns it off; `python -m app.billing.reminders --once --dry-run` shows what would go out).
Membership stays closed (`/v1/billing/status` says `enabled: false`) unless SMTP is configured. Locally, `scripts/dev_local.sh`
starts `scripts/mail_sink.py`, which prints every email to the terminal. The legal texts live in `frontend/src/legal/`; see
`docs/legal/README.md`.

## Operations: telemetry, origin lock, alerts

- **Telemetry** (`backend/app/telemetry.py`): sends request, error and log data to Application Insights when
  `APPLICATIONINSIGHTS_CONNECTION_STRING` is set and `ENVIRONMENT` is not `local`; otherwise it does nothing. `/v1/health`,
  `/v1/billing/success` and `/v1/billing/restore` are not recorded, outgoing HTTP calls (Stripe, GOV.UK) are not collected, and
  `token=` / `session_id=` values are masked in the server's own access logs (`app/logsafe.py`). Log lines never carry email
  addresses. If telemetry cannot start, the API still starts and logs an error.
- **Origin lock** (`backend/app/origin.py`): `ORIGIN_SECRET` unset = off. With it set, `ORIGIN_LOCK=report` never blocks and
  answers `X-Origin-Check: ok|missing|bad`; `ORIGIN_LOCK=enforce` (the default when a secret is set) answers 403 unless Front Door's
  `X-Origin-Verify` header matches. `/v1/health` stays open. Roll out with `infrastructure/scripts/enable_origin_lock.sh <env>`.
- **Alerts**: `infrastructure/azure/alerts.bicep` (deployed separately from `main.bicep`): availability, 5xx, slow API, container
  restarts, billing/email/origin failures in the logs, and (with `billingLive=true`) a heartbeat for the reminder job.
