// Cost alerts per environment (Blueprint section 30). Deployed separately from main.bicep so it never
// touches the database password or any running resource. Budgets alert only; they do not cap spend.
targetScope = 'resourceGroup'

@allowed(['dev', 'stg', 'prod'])
param env string
@description('Monthly amount in the subscription billing currency. prod follows the blueprint allocation.')
param monthlyAmount int
param contactEmails array
@description('First day of a month, yyyy-MM-dd. Budgets cannot start in the past beyond the current month.')
param startDate string

var thresholds = [
  { key: 'actual50', threshold: 50, type: 'Actual' }
  { key: 'actual80', threshold: 80, type: 'Actual' }
  { key: 'actual100', threshold: 100, type: 'Actual' }
  { key: 'forecast100', threshold: 100, type: 'Forecasted' }
]

resource budget 'Microsoft.Consumption/budgets@2023-05-01' = {
  name: 'budget-doodoc-${env}'
  properties: {
    category: 'Cost'
    amount: monthlyAmount
    timeGrain: 'Monthly'
    timePeriod: { startDate: startDate }
    notifications: toObject(thresholds, t => t.key, t => {
      enabled: true
      operator: 'GreaterThan'
      threshold: t.threshold
      thresholdType: t.type
      contactEmails: contactEmails
    })
  }
}
