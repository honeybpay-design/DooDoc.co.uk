/** Plan prices and the wording the law requires us to show next to the Subscribe button. One place, used by the
 * Pricing page and the legal texts. The prices must match the Stripe prices (STRIPE_PRICES). */
export type Interval = 'month' | 'year'
export type Plan = 'standard' | 'pro'

export const PRICE: Record<Plan, Record<Interval, number>> = { standard: { month: 7, year: 70 }, pro: { month: 14, year: 140 } }

/** Version of the legal texts. Bump it whenever Terms, Privacy, Refunds or Complaints change; it is recorded with each purchase. */
/** Set to true only after a solicitor has approved the texts. While false, each legal page says it is awaiting review. */
export const LEGAL_REVIEWED = false

export const LEGAL_VERSION = '1.3 (19 December 2026)'

export const pounds = (n: number) => `£${Number.isInteger(n) ? n : n.toFixed(2)}`
export const monthlyEquivalent = (plan: Plan) => Math.round((PRICE[plan].year / 12) * 100) / 100

export const PLAN_NAME: Record<Plan, string> = { standard: 'Plus', pro: 'Pro' }

/** Saved invoices included in Plus (Pro is unlimited). Must equal PLUS_INVOICE_LIMIT in backend/app/entitlements.py.
 * Owner-confirmed 2026-12-19. */
export const PLUS_INVOICE_LIMIT = 30

/** What each plan includes, for the comparison table. Free, Plus, Pro. The server enforces all of it; this is only the description. */
export const COMPARISON: { feature: string; free: string; standard: string; pro: string }[] = [
  { feature: 'Tax estimate (2026/27)', free: 'Yes', standard: 'Yes', pro: 'Yes' },
  { feature: 'Money tools: tax reserve, savings goals, emergency fund, budget', free: 'Yes', standard: 'Yes', pro: 'Yes' },
  { feature: 'Tax-To-Grow articles', free: 'Yes', standard: 'Yes', pro: 'Yes' },
  { feature: 'Invoice builder, print or PDF, e-invoice XML', free: 'Yes', standard: 'Yes', pro: 'Yes' },
  { feature: 'Lessons', free: '2 free lessons', standard: 'All 9 lessons', pro: 'All 9 lessons' },
  { feature: 'Monthly summary: this month against last, what changed, bank statement import', free: 'Example only', standard: 'Yes', pro: 'Yes' },
  { feature: 'Tax you may be able to claim back (checklist)', free: 'Yes', standard: 'Yes', pro: 'Yes' },
  { feature: 'Saved invoices (create, edit, delete, mark sent or paid)', free: 'Not included', standard: `Up to ${PLUS_INVOICE_LIMIT}`, pro: 'Unlimited' },
]

/** Key pre-contract information for one plan and billing period (DMCC Act 2024, Schedule 23, Part 1). */
export function keyInformation(plan: Plan, interval: Interval): string[] {
  const price = PRICE[plan][interval]
  const per = interval === 'month' ? 'month' : 'year'
  const lines = [
    `You will pay ${pounds(price)} every ${per}. Your membership renews automatically, and you keep paying until you end it.`,
    ...(interval === 'year' ? [`That is ${pounds(monthlyEquivalent(plan))} a month.`] : []),
    `The least you can pay is ${pounds(price)} (one ${per}). There is no minimum period, and you can end your membership at any time with no notice.`,
    'To end it, use "Manage or cancel your membership" on this page. You do not need to give a reason, and you keep access until the end of the period you have paid for.',
    interval === 'month'
      ? 'We will email you a reminder about every six months, between 7 and 14 days before a renewal payment.'
      : 'We will email you two reminders before each renewal: one 30 to 45 days before and one 7 to 14 days before.',
    interval === 'month'
      ? 'You can ask to start straight away, and then you lose your 14-day right to cancel. Details are in the refund policy.'
      : 'You can ask to start straight away, and then you lose your 14-day right to cancel. When a yearly plan renews you get a new 14-day right to cancel. Details are in the refund policy.',
    'We may change the price with at least 30 days\' notice by email, and you can end your membership before it applies.',
  ]
  return lines
}
