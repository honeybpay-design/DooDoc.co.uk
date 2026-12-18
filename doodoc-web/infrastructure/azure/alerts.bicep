// Uptime and error alerts per environment. Deployed separately from main.bicep (like budgets.bicep) so it
// never touches the database password or any running resource.
targetScope = 'resourceGroup'

@allowed(['dev', 'stg', 'prod'])
param env string
param location string = 'uksouth'
param contactEmail string
@description('Public URL the availability test calls, normally the Front Door /v1/health endpoint.')
param healthUrl string

var tags = { project: 'doodoc', env: env, owner: 'honeyb2024', managedBy: 'bicep' }

resource appi 'Microsoft.Insights/components@2020-02-02' existing = { name: 'appi-doodoc-${env}' }
resource api 'Microsoft.App/containerApps@2024-03-01' existing = { name: 'ca-doodoc-api-${env}' }

resource ag 'Microsoft.Insights/actionGroups@2023-01-01' = {
  name: 'ag-doodoc-${env}'
  location: 'global'
  tags: tags
  properties: {
    groupShortName: 'doodoc${env}'
    enabled: true
    emailReceivers: [{ name: 'owner', emailAddress: contactEmail, useCommonAlertSchema: true }]
  }
}

resource webtest 'Microsoft.Insights/webtests@2022-06-15' = {
  name: 'wt-doodoc-${env}-health'
  location: location
  tags: union(tags, { 'hidden-link:${appi.id}': 'Resource' })
  kind: 'standard'
  properties: {
    SyntheticMonitorId: 'wt-doodoc-${env}-health'
    Name: 'DooDoc ${env} health'
    Enabled: true
    Frequency: 300
    Timeout: 30
    Kind: 'standard'
    RetryEnabled: true
    Locations: [{ Id: 'emea-gb-db3-azr' }, { Id: 'emea-nl-ams-azr' }, { Id: 'emea-fr-pra-edge' }]
    Request: { RequestUrl: healthUrl, HttpVerb: 'GET', ParseDependentRequests: false }
    ValidationRules: { ExpectedHttpStatusCode: 200, SSLCheck: true, SSLCertRemainingLifetimeCheck: 7 }
  }
}

resource availability 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'alert-doodoc-${env}-availability'
  location: 'global'
  tags: tags
  properties: {
    description: 'DooDoc ${env} health check is failing from 2 or more locations'
    severity: 1
    enabled: true
    scopes: [webtest.id, appi.id]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.WebtestLocationAvailabilityCriteria'
      webTestId: webtest.id
      componentId: appi.id
      failedLocationCount: 2
    }
    actions: [{ actionGroupId: ag.id }]
  }
}

resource errors 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'alert-doodoc-${env}-api-5xx'
  location: 'global'
  tags: tags
  properties: {
    description: 'DooDoc ${env} API returned more than 5 server errors in 5 minutes'
    severity: 2
    enabled: true
    scopes: [api.id]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'api5xx'
          metricName: 'Requests'
          metricNamespace: 'Microsoft.App/containerapps'
          dimensions: [{ name: 'statusCodeCategory', operator: 'Include', values: ['5xx'] }]
          operator: 'GreaterThan'
          threshold: 5
          timeAggregation: 'Total'
          criterionType: 'StaticThresholdCriterion'
        }
      ]
    }
    actions: [{ actionGroupId: ag.id }]
  }
}
