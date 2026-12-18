using '../main.bicep'

param env = 'prod'
param pgAdminPassword = readEnvironmentVariable('PG_ADMIN_PASSWORD')
// Pipeline deploys newer tags; before a manual apply, export API_IMAGE=$(current image) to avoid reverting it.
// Image built with: az acr build -r acrdoodocprod -t doodoc-api:v0.1.0 doodoc-web/backend
param apiImage = readEnvironmentVariable('API_IMAGE', 'acrdoodocprod.azurecr.io/doodoc-api:v0.1.0')
param apiPort = 8000
param enableProbes = true
// kv-doodoc-prod is held by an old soft-deleted vault (subscription 1), so prod uses a different name
param keyVaultName = 'kv-doodoc-prod-uks'
// Only traffic that came through this Front Door (and the WAF) is served
param frontDoorId = 'dbcbcee6-3c49-4155-8f90-3a35384e54d7'
