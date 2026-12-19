import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { parseHash } from './App'
import Pricing from './Pricing'
import { COMPARISON, PLAN_NAME, PRICE } from './plans'

describe('pricing page', () => {
  const out = renderToStaticMarkup(<Pricing />)
  it('has a Free, a Plus and a Pro card with the owner-set prices', () => {
    for (const h of ['>Free<', '>Plus<', '>Pro<']) expect(out).toContain(h)
    expect(out).toContain('£0')
    expect(out).toContain(`£${PRICE.standard.month}`)
    expect(PRICE).toEqual({ standard: { month: 7, year: 70 }, pro: { month: 14, year: 140 } })
  })
  it('has a feature comparison table covering every plan', () => {
    expect(out).toContain('Compare plans')
    expect(out).toContain('<th scope="col">Free</th><th scope="col">Plus</th><th scope="col">Pro</th>')
    expect(COMPARISON.find(r => r.feature === 'Lessons')).toMatchObject({ free: '2 free lessons', standard: 'All 9 lessons', pro: 'All 9 lessons' })
    expect(COMPARISON.find(r => r.feature.startsWith('Saved invoices'))).toMatchObject({ free: 'Not included', pro: 'Unlimited' })
  })
  it('never calls the £7 plan Standard', () => {
    expect(PLAN_NAME.standard).toBe('Plus')
    const files = import.meta.glob('./**/*.{ts,tsx,md}', { query: '?raw', import: 'default', eager: true }) as Record<string, string>
    expect(Object.keys(files).length).toBeGreaterThan(20)
    for (const [f, text] of Object.entries(files)) {
      if (/\.test\.tsx?$/.test(f)) continue
      expect(text.match(/\bStandard\b(?! rate)/g) ?? [], f).toEqual([])
    }
  })
})

describe('routes', () => {
  it('give each lesson, article and saved invoice its own address', () => {
    expect(parseHash('#/learn/allowable-expenses')).toEqual({ route: '/learn', slug: 'allowable-expenses' })
    expect(parseHash('#/tax-to-grow/1257l-tax-code')).toEqual({ route: '/tax-to-grow', slug: '1257l-tax-code' })
    expect(parseHash('#/invoices/3f2a-bb')).toEqual({ route: '/invoices', slug: '3f2a-bb' })
  })
  it('ignore query strings, unknown routes and bad slugs', () => {
    expect(parseHash('#/account?checkout=success')).toEqual({ route: '/account' })
    expect(parseHash('#/signin?error=failed&next=pricing')).toEqual({ route: '/signin' })
    expect(parseHash('#/learn/../etc')).toEqual({ route: '/' })
    expect(parseHash('#/nope')).toEqual({ route: '/' })
    expect(parseHash('#pricing')).toEqual({ route: '/' })
    expect(parseHash('')).toEqual({ route: '/' })
  })
})
