param location string
param tags object
param pgName string
param pgSku string
param pgBackupDays int
param pgStorageGb int
param pgSubnetId string
param pgZoneId string
param keyVaultName string
@secure()
param pgAdminPassword string

var adminLogin = 'doodocadmin'

resource pg 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: pgName
  location: location
  tags: tags
  sku: { name: pgSku, tier: 'Burstable' }
  properties: {
    version: '16'
    administratorLogin: adminLogin
    administratorLoginPassword: pgAdminPassword
    storage: { storageSizeGB: pgStorageGb, autoGrow: 'Enabled' }
    backup: { backupRetentionDays: pgBackupDays, geoRedundantBackup: 'Disabled' }
    highAvailability: { mode: 'Disabled' }
    network: {
      delegatedSubnetResourceId: pgSubnetId
      privateDnsZoneArmResourceId: pgZoneId
      publicNetworkAccess: 'Disabled'
    }
    authConfig: { activeDirectoryAuth: 'Enabled', passwordAuth: 'Enabled', tenantId: subscription().tenantId }
  }
}

resource db 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = {
  parent: pg
  name: 'doodoc'
  properties: { charset: 'UTF8', collation: 'en_US.utf8' }
}

resource ext 'Microsoft.DBforPostgreSQL/flexibleServers/configurations@2024-08-01' = {
  parent: pg
  name: 'azure.extensions'
  properties: { value: 'PG_TRGM,VECTOR,UUID-OSSP,PGCRYPTO', source: 'user-override' }
  dependsOn: [db]
}

resource kv 'Microsoft.KeyVault/vaults@2023-07-01' existing = { name: keyVaultName }
resource pgSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: kv
  name: 'postgres-admin-password'
  properties: { value: pgAdminPassword, contentType: 'text/plain' }
}

output pgHost string = pg.properties.fullyQualifiedDomainName
output pgDb string = db.name
output pgAdminLogin string = adminLogin
