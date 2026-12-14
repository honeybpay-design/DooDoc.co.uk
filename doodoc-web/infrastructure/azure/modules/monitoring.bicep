param suffix string
param location string
param tags object
param retentionInDays int = 30

resource law 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: 'law-${suffix}'
  location: location
  tags: tags
  properties: { sku: { name: 'PerGB2018' }, retentionInDays: retentionInDays }
}

resource appi 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-${suffix}'
  location: location
  tags: tags
  kind: 'web'
  properties: { Application_Type: 'web', WorkspaceResourceId: law.id }
}

output lawId string = law.id
output lawCustomerId string = law.properties.customerId
#disable-next-line outputs-should-not-contain-secrets
output lawSharedKey string = law.listKeys().primarySharedKey
output appInsightsConnectionString string = appi.properties.ConnectionString
