using '../main.bicep'

param env = 'stg'
param pgAdminPassword = readEnvironmentVariable('PG_ADMIN_PASSWORD')
// Pipeline deploys newer tags; before a manual apply, export API_IMAGE=$(current image) to avoid reverting it.
// Image built with: az acr build -r acrdoodocstg -t doodoc-api:v0.1.0 doodoc-web/backend
param apiImage = readEnvironmentVariable('API_IMAGE', 'acrdoodocstg.azurecr.io/doodoc-api:v0.1.0')
param apiPort = 8000
param enableProbes = true
// hmrc-client-id / hmrc-client-secret are stored in this env's Key Vault by infrastructure/scripts/push_hmrc_secrets.sh
param hmrcSecretsEnabled = true
// Only traffic that came through this Front Door (and the WAF) is served
param frontDoorId = '88b6d4b5-07a8-4e9c-a842-f512f72cff65'
// Origin lock (see backend/app/origin.py and docs/LAUNCH_CHECKLIST.md). Roll out in order: off -> report -> enforce.
// A later apply without these variables switches the lock off on both Front Door and the API together.
param originLock = readEnvironmentVariable('ORIGIN_LOCK', 'off')
param originSecret = readEnvironmentVariable('ORIGIN_SECRET', '')
param customDomains = empty(readEnvironmentVariable('CUSTOM_DOMAINS', '')) ? [] : split(readEnvironmentVariable('CUSTOM_DOMAINS', ''), ',')
