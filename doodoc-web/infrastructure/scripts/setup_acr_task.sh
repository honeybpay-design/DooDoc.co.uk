#!/usr/bin/env bash
# One-time (idempotent) setup of the Azure-native CI task in the dev registry.
# Needs a GitHub fine-grained token (this repo only; Contents: read, Metadata: read, Webhooks: read & write)
# in <repo root>/.env.ci as   GITHUB_PAT=...    (file is git-ignored). The token is stored only in the ACR task, never printed.
set -euo pipefail
export MSYS_NO_PATHCONV=1   # Git Bash would otherwise rewrite /subscriptions/... IDs into Windows paths
SUB=84e45a75-b64b-47d7-9357-b9e97842f1a1
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
[ -f "$ROOT/.env.ci" ] || { echo "missing $ROOT/.env.ci (GITHUB_PAT=...)"; exit 1; }
set -a; . "$ROOT/.env.ci"; set +a; : "${GITHUB_PAT:?}"
RG=rg-doodoc-dev-uks; ACR=acrdoodocdev; ID=id-doodoc-ci-dev; TASK=doodoc-api-ci
REPO=https://github.com/honeybpay-design/DooDoc.co.uk.git

az identity create --subscription $SUB -g $RG -n $ID --tags project=doodoc env=dev -o none
CID=$(az identity show --subscription $SUB -g $RG -n $ID --query clientId -o tsv)
PID=$(az identity show --subscription $SUB -g $RG -n $ID --query principalId -o tsv)
IDRES=$(az identity show --subscription $SUB -g $RG -n $ID --query id -o tsv)
# least privilege: Contributor on the DEV resource group only (stg/prod are never touched by CI)
az role assignment create --subscription $SUB --assignee-object-id "$PID" --assignee-principal-type ServicePrincipal \
  --role Contributor --scope "/subscriptions/$SUB/resourceGroups/$RG" -o none 2>&1 | grep -v -i "already exists" || true

if az acr task show --subscription $SUB -r $ACR -n $TASK -o none 2>/dev/null; then az acr task delete --subscription $SUB -r $ACR -n $TASK --yes -o none; fi
az acr task create --subscription $SUB -r $ACR -n $TASK \
  --context "$REPO#main" --file doodoc-web/pipelines/acr-task.yaml \
  --git-access-token "$GITHUB_PAT" --commit-trigger-enabled true --pull-request-trigger-enabled false --base-image-trigger-enabled false \
  --assign-identity "$IDRES" \
  --set CI_CLIENT_ID=$CID --set SUBSCRIPTION_ID=$SUB \
  --registry $ACR -o none
echo "task created; triggering a first run"
az acr task run --subscription $SUB -r $ACR -n $TASK
