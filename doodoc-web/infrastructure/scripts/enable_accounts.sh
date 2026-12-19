#!/usr/bin/env bash
# Turn on member accounts for one environment: Microsoft Entra External ID sign-in plus the database behind it.
# NOT YET RUN against Azure (written 2026-12-19, same pattern as enable_billing.sh). Run it on stg first.
#
# Before running (one-off, in the Entra admin centre, customer tenant): create the External ID tenant, the user flow
# SignUp_SignIn (email + password), and an app registration (web) whose redirect URI is  <PUBLIC_ORIGIN>/v1/auth/callback ,
# with a client secret. Then, in YOUR shell (values are never printed or passed as arguments):
#
#   export OIDC_AUTHORITY=https://<name>.ciamlogin.com/<tenant-id>/v2.0
#   export OIDC_CLIENT_ID=<application (client) id>
#   export OIDC_CLIENT_SECRET=<client secret value>
#   export PUBLIC_ORIGIN=https://doodoc.co.uk
#   enable_accounts.sh <dev|stg|prod>
#
# What it does: stores the OIDC client secret and a generated database password for the API's low-privilege role in the
# environment's private Key Vault; points the API at them with Key Vault references (the container fetches them at start-up
# through its managed identity); sets the sign-in settings; then runs the one-off migration job (same image, owner
# credentials from the vault) that applies the schema and creates that role. The web app never holds the owner password.
# The database has no public address, so the job runs inside the private network.
set -euo pipefail
SUB=84e45a75-b64b-47d7-9357-b9e97842f1a1
E=${1:?usage: enable_accounts.sh <dev|stg|prod>}
case $E in dev|stg|prod) ;; *) echo "env must be dev|stg|prod"; exit 1;; esac
: "${OIDC_AUTHORITY:?}" "${OIDC_CLIENT_ID:?}" "${OIDC_CLIENT_SECRET:?}" "${PUBLIC_ORIGIN:?}"
case $OIDC_AUTHORITY in https://*) ;; *) echo "OIDC_AUTHORITY must start with https://"; exit 1;; esac
case $PUBLIC_ORIGIN in https://*) ;; *) echo "PUBLIC_ORIGIN must start with https://"; exit 1;; esac

RG=rg-doodoc-$E-uks; KV=kv-doodoc-$E; [ "$E" = prod ] && KV=kv-doodoc-prod-uks
APP=ca-doodoc-api-$E; JOB=job-doodoc-migrate-$E; UAMI=id-doodoc-$E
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
for i in $(seq 1 18); do
  printf %s "$OIDC_CLIENT_SECRET" > "$TMP"
  if az keyvault secret set --subscription $SUB --vault-name $KV -n oidc-client-secret --file "$TMP" --encoding utf-8 -o none 2>/dev/null; then ok=1; break; fi
  sleep 10
done
[ $ok = 1 ] || { echo "[$E] could not write to the vault"; exit 1; }
if ! az keyvault secret show --subscription $SUB --vault-name $KV -n postgres-app-password -o none 2>/dev/null; then
  put postgres-app-password "$(python -c 'import secrets; print(secrets.token_urlsafe(36))')"; echo "[$E] generated postgres-app-password"
fi
if ! az keyvault secret show --subscription $SUB --vault-name $KV -n session-secret -o none 2>/dev/null; then
  put session-secret "$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"; echo "[$E] generated session-secret"
fi

export MSYS_NO_PATHCONV=1   # Git Bash would turn the /subscriptions/... resource ids below into Windows paths
UAMI_ID=$(az identity show --subscription $SUB -g $RG -n $UAMI --query id -o tsv)
KVURI=$(az keyvault show --subscription $SUB -n $KV --query properties.vaultUri -o tsv)
ref() { echo "$1=keyvaultref:${KVURI}secrets/$2,identityref:$UAMI_ID"; }
az containerapp secret set --subscription $SUB -g $RG -n $APP -o none --secrets \
  "$(ref oidc-client-secret oidc-client-secret)" "$(ref postgres-app-password postgres-app-password)" "$(ref session-secret session-secret)" 2>&1 | grep -vE "WARNING|extension" || true
az containerapp update --subscription $SUB -g $RG -n $APP -o none --set-env-vars \
  "OIDC_AUTHORITY=$OIDC_AUTHORITY" "OIDC_CLIENT_ID=$OIDC_CLIENT_ID" "OIDC_CLIENT_SECRET=secretref:oidc-client-secret" \
  "PUBLIC_ORIGIN=$PUBLIC_ORIGIN" "SESSION_SECRET=secretref:session-secret" \
  "POSTGRES_USER=doodoc_app" "POSTGRES_PASSWORD=secretref:postgres-app-password" 2>&1 | grep -vE "WARNING|extension" || true

# One-off migration job: owner credentials stay in the job, not in the web app.
IMAGE=$(az containerapp show --subscription $SUB -g $RG -n $APP --query "properties.template.containers[0].image" -o tsv)
CAE=$(az containerapp show --subscription $SUB -g $RG -n $APP --query properties.environmentId -o tsv)
PGHOST=$(az containerapp show --subscription $SUB -g $RG -n $APP --query "properties.template.containers[0].env[?name=='POSTGRES_HOST'].value | [0]" -o tsv)
ACR=$(echo "$IMAGE" | cut -d/ -f1)
az containerapp job delete --subscription $SUB -g $RG -n $JOB --yes -o none 2>/dev/null || true
az containerapp job create --subscription $SUB -g $RG -n $JOB --environment "$CAE" --trigger-type Manual --replica-timeout 600 \
  --image "$IMAGE" --cpu 0.25 --memory 0.5Gi --command python --args "app/migrate.py" \
  --mi-user-assigned "$UAMI_ID" --registry-server "$ACR" --registry-identity "$UAMI_ID" \
  --secrets "$(ref pgadmin postgres-admin-password)" "$(ref pgapp postgres-app-password)" \
  --env-vars "ENVIRONMENT=$E" "POSTGRES_HOST=$PGHOST" "POSTGRES_DB=doodoc" "POSTGRES_ADMIN_PASSWORD=secretref:pgadmin" "APP_DB_PASSWORD=secretref:pgapp" -o none
EXEC=$(az containerapp job start --subscription $SUB -g $RG -n $JOB --query name -o tsv)
echo "[$E] migration job started ($EXEC). Check it: az containerapp job execution list -g $RG -n $JOB -o table ; logs in Log Analytics (ContainerAppConsoleLogs)"
echo "[$E] accounts wired into $APP. Redirect URI to register in Entra: $PUBLIC_ORIGIN/v1/auth/callback"
