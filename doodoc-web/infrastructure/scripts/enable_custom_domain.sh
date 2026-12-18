#!/usr/bin/env bash
# Serve a real host name (for example www.doodoc.co.uk) through this environment's Front Door, with a free managed
# certificate and the WAF in front of it. Safe to run again and again:
#
#   enable_custom_domain.sh <dev|stg|prod> <host name>
#
# Run 1: creates the custom domain in Front Door and prints the two DNS records to add at your DNS provider
#        (Fasthosts for doodoc.co.uk), then stops (exit code 2).
# Run 2, after the records exist and Front Door shows the domain as Approved (minutes to an hour): binds the domain to
#        the route and to the WAF policy, then waits until https://<host name>/v1/health answers.
#
# Nothing here changes traffic on the existing *.azurefd.net address, and the domain carries no traffic until your
# CNAME record points at Front Door. Names match modules/edge.bicep; to keep the domain after a full Bicep apply, export
# CUSTOM_DOMAINS=<host name>[,<host name>] when applying (see LAUNCH_CHECKLIST).
set -euo pipefail
export MSYS_NO_PATHCONV=1   # Git Bash would otherwise rewrite /subscriptions/... into Windows paths
SUB=84e45a75-b64b-47d7-9357-b9e97842f1a1
E=${1:?usage: enable_custom_domain.sh <dev|stg|prod> <host name>}
HOST=${2:?usage: enable_custom_domain.sh <dev|stg|prod> <host name>}
case $E in dev|stg|prod) ;; *) echo "env must be dev|stg|prod"; exit 1;; esac
HOST=$(printf %s "$HOST" | tr 'A-Z' 'a-z')
case $HOST in *.*) ;; *) echo "host name must look like www.example.co.uk"; exit 1;; esac
case $HOST in *[!a-z0-9.-]*|.*|*.|-*) echo "host name has characters that are not allowed"; exit 1;; esac

RG=${RG:-rg-doodoc-$E-uks}; PROFILE=afd-doodoc-$E; ENDPOINT=ep-doodoc-$E; ROUTE=route-api; SECPOLICY=sp-waf
DOMAIN=$(printf %s "$HOST" | tr . -)
BASE="https://management.azure.com/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.Cdn/profiles/$PROFILE"
API="api-version=2024-02-01"
az extension show -n cdn -o none 2>/dev/null || az extension add -n cdn --yes -o none

native() { if command -v cygpath >/dev/null; then cygpath -m "$1"; else printf %s "$1"; fi; }   # Windows az cannot read /tmp paths
TMP=$(mktemp); trap 'rm -f "$TMP"' EXIT
patch() {  # patch <url> <json>
  printf %s "$2" > "$TMP"
  az rest --method patch -o none --url "$1" --body "@$(native "$TMP")" >/dev/null
}

EP_HOST=$(az afd endpoint show --subscription $SUB -g "$RG" --profile-name $PROFILE --endpoint-name $ENDPOINT --query hostName -o tsv)
[ -n "$EP_HOST" ] || { echo "[$E] could not read the Front Door endpoint"; exit 1; }

# 1. The domain itself
if ! az afd custom-domain show --subscription $SUB -g "$RG" --profile-name $PROFILE --custom-domain-name $DOMAIN -o none 2>/dev/null; then
  echo "[$E] creating custom domain $HOST in Front Door"
  az afd custom-domain create --subscription $SUB -g "$RG" --profile-name $PROFILE --custom-domain-name $DOMAIN \
    --host-name "$HOST" --certificate-type ManagedCertificate --minimum-tls-version TLS12 -o none
fi
STATE=$(az afd custom-domain show --subscription $SUB -g "$RG" --profile-name $PROFILE --custom-domain-name $DOMAIN --query domainValidationState -o tsv)
TOKEN=$(az afd custom-domain show --subscription $SUB -g "$RG" --profile-name $PROFILE --custom-domain-name $DOMAIN --query validationProperties.validationToken -o tsv)
LABEL=${HOST%%.*}; ZONE=${HOST#*.}
echo
echo "DNS records to add at your DNS provider for $HOST (zone $ZONE):"
echo "  1) TXT    name: _dnsauth.$LABEL     value: $TOKEN"
echo "  2) CNAME  name: $LABEL              value: $EP_HOST"
echo "  (Some providers want the full name, _dnsauth.$HOST, or only the part before the zone, shown above.)"
echo "  Front Door validation state now: $STATE"
echo
if [ "$STATE" != "Approved" ]; then
  echo "[$E] not approved yet. Add the records, wait a few minutes, then run this script again."
  exit 2
fi

# 2. Bind to the route and to the WAF policy (a host name that is not in the security policy would skip the WAF)
DOMAIN_ID="/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.Cdn/profiles/$PROFILE/customDomains/$DOMAIN"
ROUTE_URL="$BASE/afdEndpoints/$ENDPOINT/routes/$ROUTE?$API"
ROUTE_JSON=$(az rest --method get --url "$ROUTE_URL" -o json)
NEW_ROUTE=$(printf %s "$ROUTE_JSON" | python -c 'import json,sys; r=json.load(sys.stdin); d=sys.argv[1]; ids=[x["id"] for x in r["properties"].get("customDomains") or []]; ids=ids if d.lower() in [i.lower() for i in ids] else ids+[d]; print(json.dumps({"properties":{"customDomains":[{"id":i} for i in ids]}}))' "$DOMAIN_ID")
patch "$ROUTE_URL" "$NEW_ROUTE"
echo "[$E] $HOST bound to the route"

SEC_URL="$BASE/securityPolicies/$SECPOLICY?$API"
SEC_JSON=$(az rest --method get --url "$SEC_URL" -o json)
NEW_SEC=$(printf %s "$SEC_JSON" | python -c 'import json,sys; s=json.load(sys.stdin); d=sys.argv[1]; p=s["properties"]["parameters"]; a=p["associations"][0]; ids=[x["id"] for x in a["domains"]]; ids=ids if d.lower() in [i.lower() for i in ids] else ids+[d]; a["domains"]=[{"id":i} for i in ids]; print(json.dumps({"properties":{"parameters":p}}))' "$DOMAIN_ID")
patch "$SEC_URL" "$NEW_SEC"
echo "[$E] $HOST added to the WAF policy"

# 3. Wait for the certificate and the CNAME to be live
echo "[$E] waiting for https://$HOST/v1/health (certificate issue and DNS can take up to ~30 minutes)"
for i in $(seq 1 60); do
  code=$(curl -s -m 15 -o /dev/null -w '%{http_code}' "https://$HOST/v1/health?c=$RANDOM" || true)
  [ "$code" = 200 ] && { echo "[$E] https://$HOST is live through Front Door"; exit 0; }
  echo "    [$i/60] answer: ${code:-none}"; sleep 30
done
echo "[$E] bound, but https://$HOST did not answer 200 yet. Check that the CNAME record points at $EP_HOST."
exit 1
