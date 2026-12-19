#!/usr/bin/env bash
# Turn on Stripe billing for one environment. Reads secrets from YOUR shell environment (never from arguments,
# never printed), stores them in that environment's private Key Vault, and wires them into the API container app.
#
#   export STRIPE_SECRET_KEY=...            # restricted key (rk_) or secret key (sk_)
#   export STRIPE_WEBHOOK_SECRET=whsec_...  # signing secret of this environment's webhook endpoint
#   export STRIPE_PRICES='{"standard:month":"price_..","standard:year":"price_..","pro:month":"price_..","pro:year":"price_.."}'
#   export PUBLIC_BASE_URL=https://<front-door-host-or-custom-domain>
#   export TERMS_URL=$PUBLIC_BASE_URL/#/terms   # Checkout makes the customer accept the Terms
#   export SMTP_HOST=... SMTP_PORT=587 SMTP_USER=... SMTP_PASSWORD=... SMTP_FROM="DooDoc <hello@doodoc.co.uk>"
#   enable_billing.sh <dev|stg|prod>
#
# Email is mandatory: the UK subscription rules require a confirmation, renewal reminders, a cooling-off notice for
# yearly renewals and an end-of-contract notice, all by email. Without working SMTP the API keeps membership closed.
#
# Mode guard: prod requires a LIVE key; dev and stg require a TEST (sandbox) key. SESSION_SECRET is generated
# once and kept in the vault. Re-running rotates nothing except the values you export again.
# To switch billing off: az containerapp update ... --remove-env-vars STRIPE_SECRET_KEY (the API then serves free tier only).
set -euo pipefail
SUB=84e45a75-b64b-47d7-9357-b9e97842f1a1
E=${1:?usage: enable_billing.sh <dev|stg|prod>}
case $E in dev|stg|prod) ;; *) echo "env must be dev|stg|prod"; exit 1;; esac
: "${STRIPE_SECRET_KEY:?}" "${STRIPE_WEBHOOK_SECRET:?}" "${STRIPE_PRICES:?}" "${PUBLIC_BASE_URL:?}" "${TERMS_URL:?}"
: "${SMTP_HOST:?}" "${SMTP_USER:?}" "${SMTP_PASSWORD:?}" "${SMTP_FROM:?}"
SMTP_PORT=${SMTP_PORT:-587}
case $PUBLIC_BASE_URL in https://*) ;; *) echo "PUBLIC_BASE_URL must start with https://"; exit 1;; esac
case $TERMS_URL in https://*) ;; *) echo "TERMS_URL must start with https://"; exit 1;; esac
python - "$STRIPE_PRICES" 2>/dev/null <<'PY' || { echo "STRIPE_PRICES must be JSON with keys standard:month, standard:year, pro:month, pro:year"; exit 1; }
import json,sys
d=json.loads(sys.argv[1]); need={"standard:month","standard:year","pro:month","pro:year"}
assert need <= set(d) and all(str(v).startswith("price_") for v in d.values())
PY
if [ "$E" = prod ]; then
  case $STRIPE_SECRET_KEY in sk_live_*|rk_live_*) ;; *) echo "prod needs a LIVE key (sk_live_/rk_live_)"; exit 1;; esac
else
  case $STRIPE_SECRET_KEY in sk_test_*|rk_test_*) ;; *) echo "$E needs a TEST key (sk_test_/rk_test_); refusing a live key"; exit 1;; esac
fi

RG=rg-doodoc-$E-uks; KV=kv-doodoc-$E; [ "$E" = prod ] && KV=kv-doodoc-prod-uks
APP=ca-doodoc-api-$E; UAMI=id-doodoc-$E
ME=$(az ad signed-in-user show --query id -o tsv)
IP=$(curl -s -m 10 https://api.ipify.org)
SCOPE=$(az keyvault show --subscription $SUB -n $KV --query id -o tsv)
TMP=$(mktemp)
cleanup() {
  rm -f "$TMP"
  az keyvault network-rule remove --subscription $SUB -n $KV --ip-address "$IP/32" -o none 2>/dev/null || true
  az keyvault update --subscription $SUB -n $KV --public-network-access Disabled -o none 2>/dev/null || true
  MSYS_NO_PATHCONV=1 az role assignment delete --subscription $SUB --assignee "$ME" --role "Key Vault Secrets Officer" --scope "$SCOPE" -o none 2>/dev/null || true
  echo "[$E] vault closed, temporary role removed"
}
trap cleanup EXIT
echo "[$E] opening $KV to $IP"
MSYS_NO_PATHCONV=1 az role assignment create --subscription $SUB --assignee-object-id "$ME" --assignee-principal-type User --role "Key Vault Secrets Officer" --scope "$SCOPE" -o none
az keyvault update --subscription $SUB -n $KV --public-network-access Enabled --default-action Deny -o none
az keyvault network-rule add --subscription $SUB -n $KV --ip-address "$IP/32" -o none

put() { printf %s "$2" > "$TMP"; az keyvault secret set --subscription $SUB --vault-name $KV -n "$1" --file "$TMP" --encoding utf-8 -o none; }
ok=0
for i in $(seq 1 18); do   # wait for RBAC + firewall propagation
  printf %s "$STRIPE_SECRET_KEY" > "$TMP"
  if az keyvault secret set --subscription $SUB --vault-name $KV -n stripe-secret-key --file "$TMP" --encoding utf-8 -o none 2>/dev/null; then ok=1; break; fi
  sleep 10
done
[ $ok = 1 ] || { echo "[$E] could not write to the vault"; exit 1; }
put stripe-webhook-secret "$STRIPE_WEBHOOK_SECRET"
put smtp-password "$SMTP_PASSWORD"
if ! az keyvault secret show --subscription $SUB --vault-name $KV -n session-secret -o none 2>/dev/null; then
  put session-secret "$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"; echo "[$E] generated session-secret"
fi
echo "[$E] stored stripe-secret-key, stripe-webhook-secret, smtp-password, session-secret"

export MSYS_NO_PATHCONV=1   # Git Bash would turn the /subscriptions/... resource ids below into Windows paths
UAMI_ID=$(az identity show --subscription $SUB -g $RG -n $UAMI --query id -o tsv)
KVURI=$(az keyvault show --subscription $SUB -n $KV --query properties.vaultUri -o tsv)
az containerapp secret set --subscription $SUB -g $RG -n $APP -o none --secrets \
  "stripe-secret-key=keyvaultref:${KVURI}secrets/stripe-secret-key,identityref:$UAMI_ID" \
  "stripe-webhook-secret=keyvaultref:${KVURI}secrets/stripe-webhook-secret,identityref:$UAMI_ID" \
  "session-secret=keyvaultref:${KVURI}secrets/session-secret,identityref:$UAMI_ID" \
  "smtp-password=keyvaultref:${KVURI}secrets/smtp-password,identityref:$UAMI_ID" 2>&1 | grep -vE "WARNING|extension" || true
az containerapp update --subscription $SUB -g $RG -n $APP -o none --set-env-vars \
  "STRIPE_SECRET_KEY=secretref:stripe-secret-key" "STRIPE_WEBHOOK_SECRET=secretref:stripe-webhook-secret" \
  "SESSION_SECRET=secretref:session-secret" "STRIPE_PRICES=$STRIPE_PRICES" "PUBLIC_BASE_URL=$PUBLIC_BASE_URL" \
  "TERMS_URL=$TERMS_URL" "SMTP_HOST=$SMTP_HOST" "SMTP_PORT=$SMTP_PORT" "SMTP_USER=$SMTP_USER" \
  "SMTP_PASSWORD=secretref:smtp-password" "SMTP_FROM=$SMTP_FROM" 2>&1 | grep -vE "WARNING|extension" || true
echo "[$E] billing wired into $APP. Next: add the webhook endpoint $PUBLIC_BASE_URL/v1/webhooks/stripe in Stripe"
echo "     (events: checkout.session.completed, customer.subscription.created, customer.subscription.updated,"
echo "     customer.subscription.deleted, invoice.paid, invoice.payment_failed. The subscription events and invoice.paid"
echo "     also send the legal notice emails, so do not leave any out. Accounts must be on first: run enable_accounts.sh)"
