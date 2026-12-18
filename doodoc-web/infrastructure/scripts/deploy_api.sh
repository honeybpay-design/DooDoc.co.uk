#!/usr/bin/env bash
# Azure-only deploy of the API image (no CI server needed).
#   deploy_api.sh dev [tag]        build doodoc-web/backend in ACR (acrdoodocdev) and roll out to dev
#   deploy_api.sh stg  <tag>       promote that exact image (az acr import) to stg and roll out
#   deploy_api.sh prod <tag>       same for prod (explicit tag required)
# Tag defaults to git short SHA (dev only). Health-checks /v1/health and exits non-zero if it never returns 200.
set -euo pipefail
SUB=84e45a75-b64b-47d7-9357-b9e97842f1a1
ENVN=${1:?usage: deploy_api.sh <dev|stg|prod> [tag]}
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
REPO=doodoc-api; DEV_ACR=acrdoodocdev
case $ENVN in dev|stg|prod) ;; *) echo "env must be dev|stg|prod"; exit 1;; esac
if [ "$ENVN" = dev ]; then TAG=${2:-$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}
else TAG=${2:?stg/prod need an explicit tag that already exists in $DEV_ACR}; fi
RG=rg-doodoc-$ENVN-uks; APP=ca-doodoc-api-$ENVN; ACR=acrdoodoc$ENVN; IMG=$REPO:$TAG

if [ "$ENVN" = dev ]; then
  echo "[dev] building $IMG in $DEV_ACR"
  LOG=$(mktemp)
  (cd "$ROOT/doodoc-web" && az acr build --subscription $SUB -r $DEV_ACR -t "$IMG" -f backend/Dockerfile . >"$LOG" 2>&1) \
    || { tail -40 "$LOG"; rm -f "$LOG"; echo "build failed"; exit 1; }
  rm -f "$LOG"
else
  az acr repository show --subscription $SUB -n $DEV_ACR --image "$IMG" -o none 2>/dev/null \
    || { echo "tag $TAG not found in $DEV_ACR (deploy it to dev first)"; exit 1; }
  echo "[$ENVN] importing $IMG from $DEV_ACR"
  MSYS_NO_PATHCONV=1 az acr import --subscription $SUB -n $ACR --force --source $IMG \
    --registry /subscriptions/$SUB/resourceGroups/rg-doodoc-dev-uks/providers/Microsoft.ContainerRegistry/registries/$DEV_ACR
fi
echo "[$ENVN] updating $APP -> $ACR.azurecr.io/$IMG"
az containerapp update --subscription $SUB -g $RG -n $APP --image $ACR.azurecr.io/$IMG -o none 2>&1 | grep -v -E "WARNING|extension" || true
FQDN=$(az containerapp show --subscription $SUB -g $RG -n $APP --query properties.configuration.ingress.fqdn -o tsv)
for i in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w '%{http_code}' "https://$FQDN/v1/health" || true)
  if [ "$code" = 200 ]; then echo "[$ENVN] healthy ($TAG) after $i checks: https://$FQDN"; exit 0; fi
  sleep 10
done
echo "[$ENVN] health check FAILED for $TAG"; exit 1
