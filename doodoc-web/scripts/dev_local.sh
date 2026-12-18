#!/usr/bin/env bash
# Run DooDoc locally with Stripe TEST-mode billing, end to end:
#   backend (8000) + web app (5173) + Stripe CLI forwarding webhooks to the backend.
#
#   ./scripts/dev_local.sh
#
# Secrets come from an env file that is never committed (default ../hmrc-sandbox-client/.env; override with
# ENV_FILE=...). It needs STRIPE_SECRET_KEY (sk_test_/rk_test_) and STRIPE_PRICES (JSON of price ids).
# Refuses to run with a live key. Pay with Stripe test card 4242 4242 4242 4242, any future date, any CVC.
set -euo pipefail
cd "$(dirname "$0")/.."

ENV_FILE="${ENV_FILE:-../hmrc-sandbox-client/.env}"
[ -f "$ENV_FILE" ] || { echo "Missing $ENV_FILE (set ENV_FILE=...)"; exit 1; }
set -a; . "$ENV_FILE"; set +a

case "${STRIPE_SECRET_KEY:-}" in sk_test_*|rk_test_*) ;; *) echo "Local dev needs a Stripe TEST key (sk_test_/rk_test_) in $ENV_FILE"; exit 1;; esac
[ -n "${STRIPE_PRICES:-}" ] || { echo "STRIPE_PRICES is missing in $ENV_FILE"; exit 1; }

PY=backend/.venv/Scripts/python.exe; [ -x "$PY" ] || PY=backend/.venv/bin/python
[ -x "$PY" ] || { echo "Create the backend venv first: cd backend && python -m venv .venv && .venv/bin/pip install -r requirements.txt"; exit 1; }
[ -d frontend/node_modules ] || (cd frontend && npm install)

export ENVIRONMENT=local      # required: without it the API behaves like production (no dev shortcuts, no API docs)
export PUBLIC_BASE_URL="http://localhost:5173"
export TERMS_URL="${TERMS_URL:-http://localhost:5173/#/terms}"
# Membership only opens when email works (confirmations and reminders are legal duties). Without an SMTP server of
# your own, a local sink prints every email to this terminal; its STARTTLS is off, which is only for local use.
if [ -z "${SMTP_HOST:-}" ]; then
  export SMTP_HOST=127.0.0.1 SMTP_PORT=1025 SMTP_FROM="DooDoc dev <dev@doodoc.test>" SMTP_STARTTLS=0
  (exec "$PY" scripts/mail_sink.py) &
fi
export SESSION_SECRET="${SESSION_SECRET:-$("$PY" -c 'import secrets;print(secrets.token_hex(32))')}"

STRIPE="$(command -v stripe || true)"; [ -n "$STRIPE" ] || STRIPE="$HOME/.stripe/bin/stripe"
if [ -x "$STRIPE" ] || command -v "$STRIPE" >/dev/null 2>&1; then
  export STRIPE_WEBHOOK_SECRET="$(STRIPE_API_KEY="$STRIPE_SECRET_KEY" "$STRIPE" listen --print-secret)"
else
  echo "Stripe CLI not found: webhooks will not be delivered (checkout still works)."
  export STRIPE_WEBHOOK_SECRET="whsec_local_not_listening"; STRIPE=""
fi

trap 'kill 0 2>/dev/null || true' EXIT INT TERM
# The backend reacts to subscription.* and invoice.* events: it clears its cached tier and sends the legally required notices.
EVENTS="customer.subscription.created,customer.subscription.updated,customer.subscription.deleted,invoice.paid,invoice.payment_failed"  # updated/deleted/paid also trigger the legal notice emails
if [ -n "$STRIPE" ]; then
  (STRIPE_API_KEY="$STRIPE_SECRET_KEY" "$STRIPE" listen --events "$EVENTS" --forward-to localhost:8000/v1/webhooks/stripe \
    || echo "WARNING: stripe listen stopped; webhooks are no longer delivered") &
fi
(cd backend && exec "../$PY" -m uvicorn app.main:app --port 8000) &
(cd frontend && exec npx vite --port 5173 --strictPort) &
echo "DooDoc: http://localhost:5173   API: http://127.0.0.1:8000   (Ctrl+C stops everything)"
wait
