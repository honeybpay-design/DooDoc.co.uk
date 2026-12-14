#!/usr/bin/env bash
# Usage: push_hmrc_secrets.sh <dev|stg> [...]   (reads hmrc-sandbox-client/.env; never prints secret values)
# Temporarily opens the private Key Vault to this machine's IP, grants the caller Secrets Officer, writes
# hmrc-client-id / hmrc-client-secret, then closes the vault and removes the role again.
set -euo pipefail
SUB=84e45a75-b64b-47d7-9357-b9e97842f1a1
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
ENVFILE="$ROOT/hmrc-sandbox-client/.env"
[ -f "$ENVFILE" ] || { echo "missing $ENVFILE"; exit 1; }
set -a; . "$ENVFILE"; set +a
: "${HMRC_CLIENT_ID:?}" "${HMRC_CLIENT_SECRET:?}"
ME=$(az ad signed-in-user show --query id -o tsv)
IP=$(curl -s -m 10 https://api.ipify.org)
TMP=$(mktemp); trap 'rm -f "$TMP"' EXIT
for e in "$@"; do
  [ "$e" = prod ] && { echo "refusing prod: HMRC production credentials need separate HMRC approval"; exit 1; }
  RG=rg-doodoc-$e-uks; KV=kv-doodoc-$e
  SCOPE=$(az keyvault show --subscription $SUB -n $KV --query id -o tsv)
  echo "[$e] opening $KV to $IP"
  MSYS_NO_PATHCONV=1 az role assignment create --subscription $SUB --assignee-object-id "$ME" --assignee-principal-type User --role "Key Vault Secrets Officer" --scope "$SCOPE" -o none
  cleanup() {
    az keyvault network-rule remove --subscription $SUB -n $KV --ip-address "$IP/32" -o none 2>/dev/null || true
    az keyvault update --subscription $SUB -n $KV --public-network-access Disabled -o none 2>/dev/null || true
    MSYS_NO_PATHCONV=1 az role assignment delete --subscription $SUB --assignee "$ME" --role "Key Vault Secrets Officer" --scope "$SCOPE" -o none 2>/dev/null || true
    echo "[$e] vault closed, temporary role removed"
  }
  trap 'cleanup; rm -f "$TMP"' EXIT
  az keyvault update --subscription $SUB -n $KV --public-network-access Enabled --default-action Deny -o none
  az keyvault network-rule add --subscription $SUB -n $KV --ip-address "$IP/32" -o none
  ok=0
  for i in $(seq 1 18); do   # wait for RBAC + firewall propagation
    printf %s "$HMRC_CLIENT_ID" > "$TMP"
    if az keyvault secret set --subscription $SUB --vault-name $KV -n hmrc-client-id --file "$TMP" --encoding utf-8 -o none 2>/dev/null; then ok=1; break; fi
    sleep 10
  done
  [ $ok = 1 ] || { echo "[$e] could not write secrets"; exit 1; }
  printf %s "$HMRC_CLIENT_SECRET" > "$TMP"
  az keyvault secret set --subscription $SUB --vault-name $KV -n hmrc-client-secret --file "$TMP" --encoding utf-8 -o none
  echo "[$e] stored hmrc-client-id and hmrc-client-secret"
  cleanup; trap 'rm -f "$TMP"' EXIT
done
