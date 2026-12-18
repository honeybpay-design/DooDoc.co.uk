export type Deadline = { date: string; title: string; detail: string }

/** Key UK Self Assessment dates (sole traders). Always point people to GOV.UK to confirm. */
export const DEADLINES: Deadline[] = [
  { date: '2027-01-31', title: 'File and pay for 2025/26', detail: 'Online Self Assessment return, any tax still owed and the first payment on account.' },
  { date: '2027-04-05', title: '2026/27 tax year ends', detail: 'Income and expenses from here count towards the 2027/28 year.' },
  { date: '2027-07-31', title: 'Second payment on account', detail: 'Second instalment towards your 2026/27 bill, if you pay on account.' },
  { date: '2027-10-05', title: 'Register for Self Assessment', detail: 'Last day to register if you started self-employment in 2026/27 and have not yet.' },
  { date: '2028-01-31', title: 'File and pay for 2026/27', detail: 'Online return and balancing payment for the 2026/27 tax year.' },
]

const utc = (y: number, m: number, d: number) => Date.UTC(y, m, d)

/** Whole calendar days from `today` to the ISO date `iso` (negative if past). */
export function daysUntil(iso: string, today: Date): number {
  const [y, m, d] = iso.split('-').map(Number)
  return Math.round((utc(y, m - 1, d) - utc(today.getFullYear(), today.getMonth(), today.getDate())) / 86_400_000)
}

export function upcoming(today: Date, count = 3): (Deadline & { days: number })[] {
  return DEADLINES.map(d => ({ ...d, days: daysUntil(d.date, today) })).filter(d => d.days >= 0).slice(0, count)
}

export const longDate = (iso: string) =>
  new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(iso + 'T00:00:00Z'))
