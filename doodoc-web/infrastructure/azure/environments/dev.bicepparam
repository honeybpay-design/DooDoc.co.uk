using '../main.bicep'

param env = 'dev'
param pgAdminPassword = readEnvironmentVariable('PG_ADMIN_PASSWORD')
// Image built with: az acr build -r acrdoodocdev -t doodoc-api:v0.1.0 doodoc-web/backend
param apiImage = 'acrdoodocdev.azurecr.io/doodoc-api:v0.1.0'
param apiPort = 8000
param enableProbes = true
// hmrc-client-id / hmrc-client-secret are stored in this env's Key Vault by infrastructure/scripts/push_hmrc_secrets.sh
param hmrcSecretsEnabled = true
