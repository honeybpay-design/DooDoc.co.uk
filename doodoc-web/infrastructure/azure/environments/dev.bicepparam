using '../main.bicep'

param env = 'dev'
param pgAdminPassword = readEnvironmentVariable('PG_ADMIN_PASSWORD')
// Pipeline deploys newer tags; before a manual apply, export API_IMAGE=$(current image) to avoid reverting it.
// Image built with: az acr build -r acrdoodocdev -t doodoc-api:v0.1.0 doodoc-web/backend
param apiImage = readEnvironmentVariable('API_IMAGE', 'acrdoodocdev.azurecr.io/doodoc-api:v0.1.0')
param apiPort = 8000
param enableProbes = true
// hmrc-client-id / hmrc-client-secret are stored in this env's Key Vault by infrastructure/scripts/push_hmrc_secrets.sh
param hmrcSecretsEnabled = true
