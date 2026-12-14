#!/bin/sh
# Runs inside the ACR Task (azure-cli image) with the task's user-assigned identity. Dev only.
set -eu
az login --identity --client-id "$CI_CLIENT_ID" --output none
az config set extension.use_dynamic_install=yes_without_prompt extension.dynamic_install_allow_preview=true >/dev/null 2>&1
RG=rg-doodoc-dev-uks; APP=ca-doodoc-api-dev
echo "deploying $IMAGE to $APP"
az containerapp update --subscription "$SUBSCRIPTION_ID" -g "$RG" -n "$APP" --image "$IMAGE" --output none
FQDN=$(az containerapp show --subscription "$SUBSCRIPTION_ID" -g "$RG" -n "$APP" --query properties.configuration.ingress.fqdn -o tsv)
i=0
while [ $i -lt 30 ]; do
  code=$(curl -s -o /dev/null -w '%{http_code}' "https://$FQDN/v1/health" || true)
  [ "$code" = 200 ] && { echo "healthy: https://$FQDN"; exit 0; }
  i=$((i+1)); sleep 10
done
echo "health check failed"; exit 1
