param env string
param suffix string
param location string
param tags object
@description('First two octets, e.g. 10.10')
param netPrefix string
param pgServerName string

resource vnet 'Microsoft.Network/virtualNetworks@2023-11-01' = {
  name: 'vnet-${suffix}-uks'
  location: location
  tags: tags
  properties: {
    addressSpace: { addressPrefixes: ['${netPrefix}.0.0/16'] }
    subnets: [
      {
        name: 'snet-cae'
        properties: {
          addressPrefix: '${netPrefix}.0.0/23'
          delegations: [{ name: 'aca', properties: { serviceName: 'Microsoft.App/environments' } }]
        }
      }
      {
        name: 'snet-pg'
        properties: {
          addressPrefix: '${netPrefix}.2.0/24'
          delegations: [{ name: 'pg', properties: { serviceName: 'Microsoft.DBforPostgreSQL/flexibleServers' } }]
        }
      }
      { name: 'snet-pe', properties: { addressPrefix: '${netPrefix}.3.0/24' } }
    ]
  }
}

var zoneNames = {
  kv: 'privatelink.vaultcore.azure.net'
  blob: 'privatelink.blob.${environment().suffixes.storage}'
  pg: '${pgServerName}.private.postgres.database.azure.com'
}

resource zones 'Microsoft.Network/privateDnsZones@2020-06-01' = [for z in items(zoneNames): {
  name: z.value
  location: 'global'
  tags: tags
}]

resource links 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = [for (z, i) in items(zoneNames): {
  parent: zones[i]
  name: 'link-${env}'
  location: 'global'
  properties: { virtualNetwork: { id: vnet.id }, registrationEnabled: false }
}]

output caeSubnetId string = vnet.properties.subnets[0].id
output pgSubnetId string = vnet.properties.subnets[1].id
output peSubnetId string = vnet.properties.subnets[2].id
// items() sorts keys alphabetically: blob, kv, pg
output blobZoneId string = zones[0].id
output kvZoneId string = zones[1].id
output pgZoneId string = zones[2].id
