#!/usr/bin/env bash
# Origin lock for one environment: the API only serves requests that came through Front Door (and so through the WAF
# and its rate limit). Front Door adds a secret header, X-Origin-Verify; the API checks it (backend/app/origin.py).
# X-Azure-FDID alone is not enough because the Front Door id is not a secret.
#
#   enable_origin_lock.sh <dev|stg|prod>
#
# Every run generates a NEW secret, so the same command is both the first rollout and a rotation:
#   1. Front Door: rule set rsorigin / rule AddOriginVerify (same names as modules/edge.bicep) overwrites X-Origin-Verify,
#      and the route uses that rule set.
#   2. API container app: secret origin-secret, env ORIGIN_SECRET, ORIGIN_LOCK=report (never blocks).
#   3. Waits until a request through Front Door is answered with "X-Origin-Check: ok" (rule propagation takes minutes).
#   4. Flips ORIGIN_LOCK=enforce, then checks: through Front Door still 200; straight to the container with only a valid
#      X-Azure-FDID header 403. If either check fails it goes back to ORIGIN_LOCK=report and exits non-zero.
#
# Rollback by hand: az containerapp update -g rg-doodoc-<env>-uks -n ca-doodoc-api-<env> --set-env-vars ORIGIN_LOCK=report
#                   (or ORIGIN_LOCK=off to disable entirely).
#
# Needs: az (logged in, Contributor on the resource group), curl, openssl, python. No secret is printed or written to disk.
# Known trade-off: the Front Door rule is written from a temp file, but `az containerapp secret set` has no file or stdin
# option, so the secret is briefly visible in this machine's process list there. Run it from your own machine only.
# Infrastructure-as-code alternative: set ORIGIN_SECRET and ORIGIN_LOCK for the bicepparam files (see LAUNCH_CHECKLIST).
# NOTE: do not mix the two on one environment without re-running this script after a Bicep apply, because a Bicep apply
# with ORIGIN_SECRET unset removes the rule-set binding and the container env var.
set -euo pipefail
export MSYS_NO_PATHCONV=1   # Git Bash would otherwise rewrite /subscriptions/... into Windows paths
SUB=84e45a75-b64b-47d7-9357-b9e97842f1a1
E=${1:?usage: enable_origin_lock.sh <dev|stg|prod>}
case $E in dev|stg|prod) ;; *) echo "env must be dev|stg|prod"; exit 1;; esac
RG=${RG:-rg-doodoc-$E-uks}
APP=ca-doodoc-api-$E
PROFILE=afd-doodoc-$E; ENDPOINT=ep-doodoc-$E; ROUTE=route-api; RULESET=rsorigin; RULE=AddOriginVerify

command -v openssl >/dev/null || { echo "openssl is required"; exit 1; }
command -v curl >/dev/null || { echo "curl is required"; exit 1; }
# `az afd` lives in the cdn extension; without this, a non-interactive run stops at an install prompt.
az extension show -n cdn -o none 2>/dev/null || az extension add -n cdn --yes -o none

FD_HOST=$(az afd endpoint show --subscription $SUB -g "$RG" --profile-name $PROFILE --endpoint-name $ENDPOINT --query hostName -o tsv)
FDID=$(az afd profile show --subscription $SUB -g "$RG" --profile-name $PROFILE --query frontDoorId -o tsv)
API_FQDN=$(az containerapp show --subscription $SUB -g "$RG" -n $APP --query properties.configuration.ingress.fqdn -o tsv)
[ -n "$FD_HOST" ] && [ -n "$FDID" ] && [ -n "$API_FQDN" ] || { echo "[$E] could not read Front Door or container app details"; exit 1; }
echo "[$E] Front Door https://$FD_HOST  ->  API https://$API_FQDN"

set_mode() {  # report | enforce | off
  az containerapp update --subscription $SUB -g "$RG" -n $APP -o none --set-env-vars "ORIGIN_LOCK=$1" 2>&1 | grep -vE "WARNING|extension" || true
}
# Returns the X-Origin-Check header value (lowercase) a request through Front Door gets, or "" if none.
fd_check() { curl -s -m 15 -D - -o /dev/null "https://$FD_HOST/v1/health?c=$RANDOM" | tr -d '\r' | awk -F': ' 'tolower($1)=="x-origin-check"{print tolower($2)}'; }
status_of() { curl -s -m 15 -o /dev/null -w '%{http_code}' "$@"; }
rollback() { echo "[$E] ROLLING BACK to ORIGIN_LOCK=report"; set_mode report; }

SECRET=$(openssl rand -hex 32)   # 64 hex characters, safe in headers and shell

# 1. Front Door
az afd rule-set show --subscription $SUB -g "$RG" --profile-name $PROFILE --rule-set-name $RULESET -o none 2>/dev/null \
  || az afd rule-set create --subscription $SUB -g "$RG" --profile-name $PROFILE --rule-set-name $RULESET -o none
# The rule is written with `az rest` and a body file (PUT creates or replaces it), so the secret is neither on the
# command line nor in any error text.
native() { if command -v cygpath >/dev/null; then cygpath -m "$1"; else printf %s "$1"; fi; }   # Windows python/az cannot read /tmp paths
BODY=$(mktemp); trap 'rm -f "$BODY" "${BODY2:-}"' EXIT
BODY_ARG=$(native "$BODY")
SECRET_VALUE="$SECRET" python -c 'import json,os,sys; open(sys.argv[1],"w").write(json.dumps({"properties":{"order":1,"matchProcessingBehavior":"Continue","conditions":[],"actions":[{"name":"ModifyRequestHeader","parameters":{"typeName":"DeliveryRuleHeaderActionParameters","headerAction":"Overwrite","headerName":"X-Origin-Verify","value":os.environ["SECRET_VALUE"]}}]}}))' "$BODY_ARG"
az rest --method put -o none --body "@$BODY_ARG" \
  --url "https://management.azure.com/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.Cdn/profiles/$PROFILE/ruleSets/$RULESET/rules/$RULE?api-version=2024-02-01" >/dev/null
rm -f "$BODY"
# `az afd route update` has no plain --rule-sets option in this CLI, so bind the rule set with a PATCH on the route.
RULESET_ID="/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.Cdn/profiles/$PROFILE/ruleSets/$RULESET"
BODY2=$(mktemp); BODY2_ARG=$(native "$BODY2")
python -c 'import json,sys; open(sys.argv[1],"w").write(json.dumps({"properties":{"ruleSets":[{"id":sys.argv[2]}]}}))' "$BODY2_ARG" "$RULESET_ID"
az rest --method patch -o none --body "@$BODY2_ARG" \
  --url "https://management.azure.com/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.Cdn/profiles/$PROFILE/afdEndpoints/$ENDPOINT/routes/$ROUTE?api-version=2024-02-01" >/dev/null
rm -f "$BODY2"
echo "[$E] Front Door now adds X-Origin-Verify"

# 2. API, report mode first (the header is not enforced yet, so nothing can break)
az containerapp secret set --subscription $SUB -g "$RG" -n $APP -o none --secrets "origin-secret=$SECRET" 2>&1 | grep -vE "WARNING|extension" || true
az containerapp update --subscription $SUB -g "$RG" -n $APP -o none \
  --set-env-vars "ORIGIN_SECRET=secretref:origin-secret" "ORIGIN_LOCK=report" 2>&1 | grep -vE "WARNING|extension" || true
echo "[$E] API in report mode, waiting for Front Door to confirm the header (up to ~15 minutes)"

# 3. Wait until the header really arrives (new revision up AND Front Door rule propagated)
ok=0
for i in $(seq 1 45); do
  r=$(fd_check || true)
  if [ "$r" = ok ]; then ok=1; break; fi
  echo "    [$i/45] X-Origin-Check='${r:-none}'"; sleep 20
done
if [ $ok != 1 ]; then echo "[$E] Front Door never delivered the secret. Left in report mode (harmless)."; exit 1; fi
echo "[$E] confirmed: requests through Front Door carry the right secret"

# 4. Enforce and verify
set_mode enforce
sleep 30
good=0
for i in $(seq 1 18); do   # wait for the enforcing revision to take traffic
  via_fd=$(status_of "https://$FD_HOST/v1/academy/lessons?c=$RANDOM" || true)
  direct=$(status_of -H "X-Azure-FDID: $FDID" "https://$API_FQDN/v1/academy/lessons" || true)
  echo "    [$i/18] via Front Door: $via_fd (want 200), direct with FDID only: $direct (want 403)"
  if [ "$via_fd" = 200 ] && [ "$direct" = 403 ]; then good=1; break; fi
  sleep 10
done
if [ $good != 1 ]; then rollback; echo "[$E] enforce did not verify"; exit 1; fi
echo "[$E] origin lock is ENFORCED. Re-run this script any time to rotate the secret."
