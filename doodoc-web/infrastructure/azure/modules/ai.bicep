param suffix string
param location string
param tags object
param searchSku string
param uamiPrincipalId string

var roles = {
  cogUser: 'a97b65f3-24c7-4388-baec-2e87135dc908'
  searchIndexData: '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  searchServiceContributor: '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
}

// OCR: Azure Document Intelligence
resource di 'Microsoft.CognitiveServices/accounts@2024-10-01' = {
  name: 'di-${suffix}'
  location: location
  tags: tags
  kind: 'FormRecognizer'
  sku: { name: 'S0' }
  properties: { customSubDomainName: 'di-${suffix}', publicNetworkAccess: 'Enabled', disableLocalAuth: true }
}

// AI gateway: Microsoft Foundry (AIServices) account + project. Model deployments are added separately after quota/region review.
resource ai 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: 'ai-${suffix}'
  location: location
  tags: tags
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: 'ai-${suffix}'
    allowProjectManagement: true
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true
  }
}
resource aiProject 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: ai
  name: 'doodoc'
  location: location
  tags: tags
  identity: { type: 'SystemAssigned' }
  properties: { displayName: 'DooDoc ${suffix}', description: 'DooDoc AI project (${suffix})' }
}

// Retrieval: Azure AI Search
resource srch 'Microsoft.Search/searchServices@2024-06-01-preview' = {
  name: 'srch-${suffix}'
  location: location
  tags: tags
  sku: { name: searchSku }
  properties: {
    replicaCount: 1
    partitionCount: 1
    hostingMode: 'default'
    publicNetworkAccess: 'enabled'
    // Entra-only on paid tiers (authOptions must be null when local auth is disabled); free tier keeps keys
    disableLocalAuth: searchSku != 'free'
  }
}

resource raDi 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: di
  name: guid(di.id, uamiPrincipalId, roles.cogUser)
  properties: { principalId: uamiPrincipalId, principalType: 'ServicePrincipal', roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.cogUser) }
}
resource raAi 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  name: guid(ai.id, uamiPrincipalId, roles.cogUser)
  properties: { principalId: uamiPrincipalId, principalType: 'ServicePrincipal', roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.cogUser) }
}
resource raSrchData 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: srch
  name: guid(srch.id, uamiPrincipalId, roles.searchIndexData)
  properties: { principalId: uamiPrincipalId, principalType: 'ServicePrincipal', roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchIndexData) }
}

output diEndpoint string = di.properties.endpoint
output aiEndpoint string = ai.properties.endpoint
output searchEndpoint string = 'https://${srch.name}.search.windows.net'
