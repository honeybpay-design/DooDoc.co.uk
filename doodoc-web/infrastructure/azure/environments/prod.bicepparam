using '../main.bicep'

param env = 'prod'
param pgAdminPassword = readEnvironmentVariable('PG_ADMIN_PASSWORD')
// Image built with: az acr build -r acrdoodocprod -t doodoc-api:v0.1.0 doodoc-web/backend
param apiImage = 'acrdoodocprod.azurecr.io/doodoc-api:v0.1.0'
param apiPort = 8000
param enableProbes = true
// kv-doodoc-prod is held by an old soft-deleted vault (subscription 1), so prod uses a different name
param keyVaultName = 'kv-doodoc-prod-uks'
