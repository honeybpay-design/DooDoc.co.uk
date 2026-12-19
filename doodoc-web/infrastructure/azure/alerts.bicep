// Uptime and error alerts per environment. Deployed separately from main.bicep (like budgets.bicep) so it
// never touches the database password or any running resource.
targetScope = 'resourceGroup'

@allowed(['dev', 'stg', 'prod'])
param env string
param location string = 'uksouth'
param contactEmail string
@description('Public URL the availability test calls, normally the Front Door /v1/health endpoint.')
param healthUrl string
@description('Set true once Stripe billing is live. Turns on the check that the daily renewal-reminder job is still running (a missed reminder is a legal breach, not just a bug).')
param billingLive bool = false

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

// ---- Application-level alerts (need the API to send telemetry: APPLICATIONINSIGHTS_CONNECTION_STRING) ----

// Slow API. Average over 15 minutes; /v1/health, Stripe return and restore URLs are excluded from telemetry.
resource latency 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'alert-doodoc-${env}-api-latency'
  location: 'global'
  tags: tags
  properties: {
    description: 'DooDoc ${env} API average response time above 2 seconds for 15 minutes'
    severity: 3
    enabled: true
    scopes: [appi.id]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT15M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'avgDuration'
          metricName: 'requests/duration'
          metricNamespace: 'microsoft.insights/components'
          operator: 'GreaterThan'
          threshold: 2000
          timeAggregation: 'Average'
          criterionType: 'StaticThresholdCriterion'
        }
      ]
    }
    actions: [{ actionGroupId: ag.id }]
  }
}

// Crash loops or repeated restarts of the API container.
resource restarts 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'alert-doodoc-${env}-api-restarts'
  location: 'global'
  tags: tags
  properties: {
    description: 'DooDoc ${env} API container restarted more than twice in 15 minutes'
    severity: 2
    enabled: true
    scopes: [api.id]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT15M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'restartCount'
          metricName: 'RestartCount'
          metricNamespace: 'Microsoft.App/containerapps'
          operator: 'GreaterThan'
          threshold: 2
          timeAggregation: 'Total'
          criterionType: 'StaticThresholdCriterion'
        }
      ]
    }
    actions: [{ actionGroupId: ag.id }]
  }
}

// Business-critical failures the API logs at WARNING or ERROR (severityLevel >= 2): Stripe unreachable, webhook
// signature rejected, legal notice or reminder emails that did not go out, requests rejected by the origin lock.
// The messages never contain email addresses or tokens.
resource appFailures 'Microsoft.Insights/scheduledQueryRules@2022-06-15' = {
  name: 'alert-doodoc-${env}-app-failures'
  location: location
  tags: tags
  properties: {
    displayName: 'DooDoc ${env} billing, email or origin failures'
    description: 'The API logged a Stripe, email, reminder or origin-lock failure in the last 15 minutes'
    severity: 2
    enabled: true
    scopes: [appi.id]
    evaluationFrequency: 'PT15M'
    windowSize: 'PT15M'
    criteria: {
      allOf: [
        {
          query: '''
traces
| where severityLevel >= 2
| where message has_any ("Stripe tier lookup failed", "Stripe webhook rejected", "email failed", "could not be sent", "renewal reminder failed", "FAILED", "request rejected: origin", "notice for Stripe event failed")
'''
          timeAggregation: 'Count'
          operator: 'GreaterThan'
          threshold: 0
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    autoMitigate: true
    actions: { actionGroups: [ag.id] }
  }
}

// ---- Security alerts (docs/standards/DOO-SEC-005). The API writes one line per security event, `SECURITY event=<name> ...`
// (backend/app/security_log.py), without email addresses, names or amounts. These rules count them. ----
@description('Failed sign-ins in 15 minutes that raise an alert (many people mistyping at once is rare; an attack is not).')
param loginFailureThreshold int = 10
@description('Rejected sessions, forced re-sign-ins and rate-limit hits in 15 minutes that raise an alert.')
param suspiciousThreshold int = 40
@description('Downloads, erasures and account deletions in one hour that raise an alert (a wave of them can mean stolen sessions or data being taken).')
param dataActionThreshold int = 15

resource loginFailures 'Microsoft.Insights/scheduledQueryRules@2022-06-15' = {
  name: 'alert-doodoc-${env}-sec-login-failures'
  location: location
  tags: tags
  properties: {
    displayName: 'DooDoc ${env} security: many failed sign-ins'
    description: 'Failed sign-in callbacks (bad state, bad code, bad token) reached the threshold in 15 minutes. Follow DOO-SEC-005.'
    severity: 2
    enabled: true
    scopes: [appi.id]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT15M'
    criteria: {
      allOf: [
        {
          query: 'traces | where message has "SECURITY event=login_failed"'
          timeAggregation: 'Count'
          operator: 'GreaterThanOrEqual'
          threshold: loginFailureThreshold
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    autoMitigate: true
    actions: { actionGroups: [ag.id] }
  }
}

resource suspiciousTraffic 'Microsoft.Insights/scheduledQueryRules@2022-06-15' = {
  name: 'alert-doodoc-${env}-sec-suspicious'
  location: location
  tags: tags
  properties: {
    displayName: 'DooDoc ${env} security: rejected sessions or rate limits'
    description: 'Unknown or expired session cookies, forced re-sign-ins and rate-limit hits reached the threshold in 15 minutes. Follow DOO-SEC-005.'
    severity: 3
    enabled: true
    scopes: [appi.id]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT15M'
    criteria: {
      allOf: [
        {
          query: 'traces | where message has_any ("SECURITY event=session_rejected", "SECURITY event=reauth_required", "SECURITY event=rate_limited")'
          timeAggregation: 'Count'
          operator: 'GreaterThanOrEqual'
          threshold: suspiciousThreshold
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    autoMitigate: true
    actions: { actionGroups: [ag.id] }
  }
}

resource dataActions 'Microsoft.Insights/scheduledQueryRules@2022-06-15' = {
  name: 'alert-doodoc-${env}-sec-data-actions'
  location: location
  tags: tags
  properties: {
    displayName: 'DooDoc ${env} security: many downloads, erasures or account deletions'
    description: 'Data downloads, erasures and account deletions reached the threshold in one hour. Follow DOO-SEC-005.'
    severity: 2
    enabled: true
    scopes: [appi.id]
    evaluationFrequency: 'PT15M'
    windowSize: 'PT1H'
    criteria: {
      allOf: [
        {
          query: 'traces | where message has_any ("SECURITY event=data_export", "SECURITY event=data_erase", "SECURITY event=account_deleted")'
          timeAggregation: 'Count'
          operator: 'GreaterThanOrEqual'
          threshold: dataActionThreshold
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    autoMitigate: true
    actions: { actionGroups: [ag.id] }
  }
}

// Heartbeat: the in-process reminder job logs "renewal reminders: N checked, N sent" on every pass (every 6 hours by
// default). Silence for 12 hours means the job is dead or stuck, so renewal reminders would silently stop.
// Only meaningful once billing is live, so it is off by default.
resource reminderHeartbeat 'Microsoft.Insights/scheduledQueryRules@2022-06-15' = if (billingLive) {
  name: 'alert-doodoc-${env}-reminder-heartbeat'
  location: location
  tags: tags
  properties: {
    displayName: 'DooDoc ${env} renewal reminder job silent'
    description: 'No "renewal reminders:" log line for 12 hours. Check the API container and REMINDERS_POLL.'
    severity: 2
    enabled: true
    scopes: [appi.id]
    evaluationFrequency: 'PT1H'
    windowSize: 'PT12H'
    criteria: {
      allOf: [
        {
          query: '''
traces
| where message startswith "renewal reminders:"
'''
          timeAggregation: 'Count'
          operator: 'LessThan'
          threshold: 1
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    autoMitigate: true
    actions: { actionGroups: [ag.id] }
  }
}
