import { describe, expect, it } from 'vitest'
import { daysUntil, longDate, upcoming } from './dates'

describe('deadlines', () => {
  it('counts calendar days', () => {
    expect(daysUntil('2027-01-31', new Date(2026, 11, 18))).toBe(44)
    expect(daysUntil('2026-12-18', new Date(2026, 11, 18))).toBe(0)
    expect(daysUntil('2026-12-17', new Date(2026, 11, 18))).toBe(-1)
  })
  it('lists only future dates in order, capped', () => {
    const u = upcoming(new Date(2027, 3, 6), 2)
    expect(u.map(d => d.date)).toEqual(['2027-07-31', '2027-10-05'])
  })
  it('includes today', () => {
    expect(upcoming(new Date(2027, 0, 31))[0].days).toBe(0)
  })
  it('formats dates in en-GB', () => {
    expect(longDate('2027-01-31')).toBe('31 January 2027')
  })
})
