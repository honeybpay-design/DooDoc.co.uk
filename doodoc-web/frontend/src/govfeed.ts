export type Item = {
  id: string; title: string; summary: string; url: string; published: string
  source: string; source_name: string; topic: string; kind: string
}
export type Feed = { checked_at: string | null; unavailable: string[]; licence: string; sources: { key: string; name: string; topic: string }[]; items: Item[] }

const DAY = 86_400_000

/** Links come from an external feed: only ever render official GOV.UK addresses. */
export const safeGovUrl = (u: string) => u.startsWith('https://www.gov.uk/')

/** Published in the last `days` days (and not dated in the future). */
export const isNew = (iso: string, now: Date = new Date(), days = 7) => {
  const t = Date.parse(iso)
  return !Number.isNaN(t) && t <= now.getTime() + DAY && now.getTime() - t < days * DAY
}

const dayStart = (d: Date) => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())

export function ago(iso: string, now: Date = new Date()): string {
  const t = new Date(iso)
  if (Number.isNaN(t.getTime())) return ''
  const days = Math.round((dayStart(now) - dayStart(t)) / DAY)
  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days < 14) return `${days} days ago`
  return new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }).format(t)
}
