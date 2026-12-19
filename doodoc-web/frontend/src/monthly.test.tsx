import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Locked, Summary, monthLabel, type Monthly } from './MonthlySummary'
import TaxBack, { ITEMS } from './TaxBack'

const data: Monthly = {
  month: '2026-07', previous_month: '2026-06', partial: true, compared_through_day: 12, compared_with: 'the same days of last month',
  income: '2000.00', expenses: '730.00', net: '1270.00', previous: { income: '2000.00', expenses: '400.00', net: '1600.00' }, expense_change_percent: 83,
  categories: [{ category: 'Travel', this_month: '420.00', last_month: '100.00', change: '320.00', change_percent: 320 }],
  top_expenses: [{ date: '2026-07-04', description: 'Trainline', category: 'Travel', amount: '420.00' }],
  alerts: [{ level: 'warn', text: 'You have spent £330.00 more than the same days of last month.' }],
  trend: [{ month: '2026-07', income: '2000.00', expenses: '730.00', net: '1270.00' }], note: '', categories_suggested: { expense: [], income: [] },
}

describe('monthly summary', () => {
  it('says what it compares with and shows the rise and its cause', () => {
    const out = renderToStaticMarkup(<Summary d={data} />)
    expect(out).toContain('up to day 12')
    expect(out).toContain('same days last month')
    expect(out).toContain('£330.00 more than the same days of last month')
    expect(out).toContain('Worth a look')
    expect(out).toContain('+£320.00 (+320%)')
    expect(out).toContain('Trainline')
  })
  it('announces alerts politely and labels the tables for screen readers', () => {
    const out = renderToStaticMarkup(<Summary d={data} />)
    expect(out).toContain('role="status"'); expect(out).toContain('aria-live="polite"')
    expect(out).toContain('<th scope="row">Travel')
  })
  it('formats month names', () => { expect(monthLabel('2026-07')).toBe('July 2026'); expect(monthLabel('junk')).toBe('junk') })
  it('shows free visitors an example labelled as made up, and a sign-in or upgrade route', () => {
    const free = renderToStaticMarkup(<Locked signedIn />)
    expect(free).toContain('made-up numbers'); expect(free).toContain('#/pricing')
    expect(renderToStaticMarkup(<Locked signedIn={false} />)).toContain('/v1/auth/login')
  })
})

describe('tax you may be able to get back', () => {
  it('starts with nothing ticked and stores nothing', () => {
    const out = renderToStaticMarkup(<TaxBack />)
    expect(out).toContain('This page stores nothing')
    expect(out).not.toContain('checked=""')
    for (const i of ITEMS) expect(out).toContain(i.who)
  })
  it('every item points to official GOV.UK pages and a guide that exists', () => {
    const slugs = ['when-you-can-get-a-tax-refund', 'how-to-claim-a-tax-refund', 'marriage-allowance-and-reliefs']
    for (const i of ITEMS) { expect(i.sources.length).toBeGreaterThan(0); expect(slugs).toContain(i.read); for (const s of i.sources) expect(s.path).toMatch(/^\/[a-z0-9\-/]+$/) }
  })
  it('warns about the claim deadline and about scams', () => {
    const out = renderToStaticMarkup(<TaxBack />)
    expect(out).toContain('within 4 years'); expect(out).toContain('Claiming is free')
  })
})
