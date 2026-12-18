// DooDoc.co.uk - Azure baseline (Blueprint v2027.1, section 19). One deployment per environment/resource group.
targetScope = 'resourceGroup'

@allowed(['dev', 'stg', 'prod'])
param env string = 'dev'
param location string = 'uksouth'
@secure()
@description('PostgreSQL admin password; stored in Key Vault as postgres-admin-password')
param pgAdminPassword string
@description('API container image. Placeholder until the real image is pushed to ACR.')
param apiImage string = 'mcr.microsoft.com/k8se/quickstart:latest'
param apiPort int = 80
param enableProbes bool = false
param keyVaultName string = 'kv-doodoc-${env}'
@description('HMRC sandbox for dev/stg. Production API needs separate HMRC production approval.')
param hmrcBaseUrl string = 'https://test-api.service.hmrc.gov.uk'

param hmrcSecretsEnabled bool = false
@description('Front Door profile id (afd-doodoc-<env> frontDoorId). Leave empty to leave the API directly reachable (dev).')
param frontDoorId string = ''
@allowed(['off', 'report', 'enforce'])
@description('Origin lock (backend/app/origin.py). off: nothing. report: Front Door adds the secret header and the API only reports whether it saw it. enforce: the API rejects requests without it. Roll out off -> report -> enforce.')
param originLock string = 'off'
@secure()
@description('Shared secret that Front Door adds as X-Origin-Verify and the API checks. Required unless originLock is off.')
param originSecret string = ''
@description('Custom host names for Front Door, e.g. [\'www.doodoc.co.uk\']. Leave empty until the DNS records exist.')
param customDomains array = []

var suffix = 'doodoc-${env}'
var tags = { project: 'doodoc', env: env, owner: 'honeyb2024', managedBy: 'bicep' }
var pgName = 'psql-${suffix}-uks'

var envCfg = {
  dev: { net: '10.10', pgSku: 'Standard_B1ms', pgBackupDays: 7, pgStorageGb: 32, storageSku: 'Standard_LRS', acrSku: 'Basic', searchSku: 'free', lawRetention: 30, minReplicas: 0, maxReplicas: 2 }
  stg: { net: '10.20', pgSku: 'Standard_B1ms', pgBackupDays: 7, pgStorageGb: 32, storageSku: 'Standard_ZRS', acrSku: 'Standard', searchSku: 'basic', lawRetention: 30, minReplicas: 0, maxReplicas: 3 }
  prod: { net: '10.30', pgSku: 'Standard_B2s', pgBackupDays: 14, pgStorageGb: 64, storageSku: 'Standard_ZRS', acrSku: 'Standard', searchSku: 'basic', lawRetention: 90, minReplicas: 1, maxReplicas: 5 }
}
var cfg = envCfg[env]

module monitoring 'modules/monitoring.bicep' = {
  name: 'monitoring'
  params: { suffix: suffix, location: location, tags: tags, retentionInDays: cfg.lawRetention }
}

module network 'modules/network.bicep' = {
  name: 'network'
  params: { env: env, suffix: suffix, location: location, tags: tags, netPrefix: cfg.net, pgServerName: pgName }
}

module core 'modules/core.bicep' = {
  name: 'core'
  params: {
    suffix: suffix, env: env, location: location, tags: tags
    peSubnetId: network.outputs.peSubnetId
    kvZoneId: network.outputs.kvZoneId
    blobZoneId: network.outputs.blobZoneId
    keyVaultName: keyVaultName
    storageName: 'stdoodoc${env}uks'
    acrName: 'acrdoodoc${env}'
    storageSku: cfg.storageSku
    acrSku: cfg.acrSku
  }
}

module data 'modules/data.bicep' = {
  name: 'data'
  params: {
    location: location, tags: tags
    pgName: pgName, pgSku: cfg.pgSku, pgBackupDays: cfg.pgBackupDays, pgStorageGb: cfg.pgStorageGb
    pgSubnetId: network.outputs.pgSubnetId
    pgZoneId: network.outputs.pgZoneId
    keyVaultName: keyVaultName
    pgAdminPassword: pgAdminPassword
  }
  dependsOn: [core]
}

module ai 'modules/ai.bicep' = {
  name: 'ai'
  params: { suffix: suffix, location: location, tags: tags, searchSku: cfg.searchSku, uamiPrincipalId: core.outputs.uamiPrincipalId }
}

module apps 'modules/apps.bicep' = {
  name: 'apps'
  params: {
    suffix: suffix, location: location, tags: tags, env: env
    caeSubnetId: network.outputs.caeSubnetId
    lawCustomerId: monitoring.outputs.lawCustomerId
    lawSharedKey: monitoring.outputs.lawSharedKey
    uamiId: core.outputs.uamiId
    uamiClientId: core.outputs.uamiClientId
    acrLoginServer: core.outputs.acrLoginServer
    apiImage: apiImage
    apiPort: apiPort
    enableProbes: enableProbes
    minReplicas: cfg.minReplicas
    maxReplicas: cfg.maxReplicas
    hmrcBaseUrl: hmrcBaseUrl
    hmrcSecretsEnabled: hmrcSecretsEnabled
    frontDoorId: frontDoorId
    originLock: originLock
    originSecret: originSecret
    appInsightsConnectionString: monitoring.outputs.appInsightsConnectionString
    kvUri: core.outputs.kvUri
    sbFqdn: core.outputs.sbFqdn
    blobEndpoint: core.outputs.blobEndpoint
    diEndpoint: ai.outputs.diEndpoint
    aiEndpoint: ai.outputs.aiEndpoint
    searchEndpoint: ai.outputs.searchEndpoint
    pgHost: data.outputs.pgHost
    pgDb: data.outputs.pgDb
  }
}

module edge 'modules/edge.bicep' = {
  name: 'edge'
  params: { suffix: suffix, env: env, tags: tags, apiFqdn: apps.outputs.apiFqdn, originLock: originLock, originSecret: originSecret, customDomains: customDomains }
}

output apiFqdn string = apps.outputs.apiFqdn
output frontDoorHost string = edge.outputs.frontDoorHost
output acrLoginServer string = core.outputs.acrLoginServer
output keyVaultUri string = core.outputs.kvUri
