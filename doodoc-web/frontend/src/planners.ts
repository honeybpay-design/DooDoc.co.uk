// Money helpers work in whole pence so there is no floating-point drift. All results are estimates.
export const toPence = (pounds: string): number => Math.round(Number(pounds) * 100)

export type Plan = { monthly: number; note?: string }

/** Monthly amount needed to reach `target` from `saved` within `months`. */
export function savingsPlan(targetP: number, savedP: number, months: number): Plan {
  if (months < 1) return { monthly: 0, note: 'Choose at least one month.' }
  const gap = Math.max(targetP - savedP, 0)
  return { monthly: Math.ceil(gap / months) }
}

/** Whole months to reach `target` at `monthly` (ignores interest). Null if it never will. */
export function monthsToGoal(targetP: number, savedP: number, monthlyP: number): number | null {
  const gap = Math.max(targetP - savedP, 0)
  if (gap === 0) return 0
  return monthlyP > 0 ? Math.ceil(gap / monthlyP) : null
}

/** Emergency fund: essential monthly spend multiplied by months of cover. */
export function emergencyFund(essentialP: number, months: number, savedP: number) {
  const target = essentialP * months
  return { target, gap: Math.max(target - savedP, 0) }
}

/** Rule-of-thumb 50/30/20 split of take-home money; savings takes the rounding remainder. */
export function budgetSplit(takeHomeP: number) {
  const needs = Math.round(takeHomeP * 0.5)
  const wants = Math.round(takeHomeP * 0.3)
  return { needs, wants, savings: takeHomeP - needs - wants }
}

/** Tax reserve: how much to put aside each month to cover an estimated bill. */
export function taxReserve(estimatedTaxP: number, savedP: number, monthsLeft: number): Plan {
  if (monthsLeft < 1) return { monthly: 0, note: 'Choose at least one month.' }
  return { monthly: Math.ceil(Math.max(estimatedTaxP - savedP, 0) / monthsLeft) }
}
