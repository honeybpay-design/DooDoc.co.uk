param suffix string
param location string
param tags object
param env string
param caeSubnetId string
param lawCustomerId string
@secure()
param lawSharedKey string
param uamiId string
param uamiClientId string
param acrLoginServer string
param apiImage string
param apiPort int
param enableProbes bool
param minReplicas int
param maxReplicas int
param hmrcBaseUrl string
param hmrcSecretsEnabled bool
@description('Front Door profile id. When set, the API only serves traffic that came through that Front Door (and so the WAF).')
param frontDoorId string = ''
param originLock string = 'off'
@secure()
param originSecret string = ''
param appInsightsConnectionString string
param kvUri string
param sbFqdn string
param blobEndpoint string
param diEndpoint string
param aiEndpoint string
param searchEndpoint string
param pgHost string
param pgDb string

resource cae 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: 'cae-${suffix}'
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: { destination: 'log-analytics', logAnalyticsConfiguration: { customerId: lawCustomerId, sharedKey: lawSharedKey } }
    vnetConfiguration: { infrastructureSubnetId: caeSubnetId, internal: false }
    workloadProfiles: [{ name: 'Consumption', workloadProfileType: 'Consumption' }]
    zoneRedundant: false
  }
}

var baseEnv = [
  { name: 'ENVIRONMENT', value: env }
  { name: 'AZURE_CLIENT_ID', value: uamiClientId }
  { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsightsConnectionString }
  { name: 'KEY_VAULT_URI', value: kvUri }
  { name: 'SERVICEBUS_FQDN', value: sbFqdn }
  { name: 'BLOB_ENDPOINT', value: blobEndpoint }
  { name: 'DOCUMENT_INTELLIGENCE_ENDPOINT', value: diEndpoint }
  { name: 'AI_ENDPOINT', value: aiEndpoint }
  { name: 'SEARCH_ENDPOINT', value: searchEndpoint }
  { name: 'POSTGRES_HOST', value: pgHost }
  { name: 'POSTGRES_DB', value: pgDb }
  { name: 'HMRC_BASE_URL', value: hmrcBaseUrl }
]
var commonEnv = concat(baseEnv, empty(frontDoorId) ? [] : [{ name: 'FRONT_DOOR_ID', value: frontDoorId }])

// Origin lock: the secret is a container app secret, never an env value in plain text. The mode says whether the API
// only reports (report) or rejects (enforce). Only the API app gets it; the worker and job are not internet-facing.
var lockOn = originLock != 'off' && !empty(originSecret)
var originSecrets = lockOn ? [{ name: 'origin-secret', value: originSecret }] : []
var originEnv = lockOn ? [
  { name: 'ORIGIN_SECRET', secretRef: 'origin-secret' }
  { name: 'ORIGIN_LOCK', value: originLock }
] : []

// HMRC credentials come from Key Vault via the app's managed identity (secrets must already exist in the vault).
var hmrcSecrets = hmrcSecretsEnabled ? [
  { name: 'hmrc-client-id', keyVaultUrl: '${kvUri}secrets/hmrc-client-id', identity: uamiId }
  { name: 'hmrc-client-secret', keyVaultUrl: '${kvUri}secrets/hmrc-client-secret', identity: uamiId }
] : []
var hmrcEnv = hmrcSecretsEnabled ? [
  { name: 'HMRC_CLIENT_ID', secretRef: 'hmrc-client-id' }
  { name: 'HMRC_CLIENT_SECRET', secretRef: 'hmrc-client-secret' }
] : []

var identity = { type: 'UserAssigned', userAssignedIdentities: { '${uamiId}': {} } }
var registries = [{ server: acrLoginServer, identity: uamiId }]

resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'ca-doodoc-api-${env}'
  location: location
  tags: tags
  identity: identity
  properties: {
    managedEnvironmentId: cae.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      registries: registries
      secrets: concat(hmrcSecrets, originSecrets)
      ingress: { external: true, targetPort: apiPort, transport: 'auto', allowInsecure: false }
    }
    template: {
      containers: [
        {
          name: 'api'
          image: apiImage
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: concat(commonEnv, hmrcEnv, originEnv)
          probes: enableProbes ? [
            { type: 'Liveness', httpGet: { path: '/v1/health', port: apiPort }, periodSeconds: 30 }
            { type: 'Readiness', httpGet: { path: '/v1/health', port: apiPort }, periodSeconds: 10 }
          ] : []
        }
      ]
      scale: {
        minReplicas: minReplicas
        maxReplicas: maxReplicas
        rules: [{ name: 'http', http: { metadata: { concurrentRequests: '50' } } }]
      }
    }
  }
}

// Worker: placeholder image until worker code exists; scales to zero.
resource worker 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'ca-doodoc-worker-${env}'
  location: location
  tags: tags
  identity: identity
  properties: {
    managedEnvironmentId: cae.id
    workloadProfileName: 'Consumption'
    configuration: { activeRevisionsMode: 'Single', registries: registries }
    template: {
      containers: [{ name: 'worker', image: 'mcr.microsoft.com/k8se/quickstart:latest', resources: { cpu: json('0.25'), memory: '0.5Gi' }, env: commonEnv }]
      scale: { minReplicas: 0, maxReplicas: 2 }
    }
  }
}

// Tax-policy monitoring job: manual trigger until a schedule/image exist.
resource policyJob 'Microsoft.App/jobs@2024-03-01' = {
  name: 'job-doodoc-tax-policy-${env}'
  location: location
  tags: tags
  identity: identity
  properties: {
    environmentId: cae.id
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Manual'
      replicaTimeout: 1800
      replicaRetryLimit: 1
      manualTriggerConfig: { parallelism: 1, replicaCompletionCount: 1 }
      registries: registries
    }
    template: {
      containers: [{ name: 'tax-policy', image: 'mcr.microsoft.com/k8se/quickstart-jobs:latest', resources: { cpu: json('0.25'), memory: '0.5Gi' }, env: commonEnv }]
    }
  }
}

output apiFqdn string = api.properties.configuration.ingress.fqdn
output apiName string = api.name
