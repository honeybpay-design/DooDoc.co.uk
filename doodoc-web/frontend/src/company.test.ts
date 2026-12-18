import { describe, expect, it } from 'vitest'
import { COMPANY, EXPLORE, LEGAL, SUPPORT_EMAIL } from './company'

describe('company details', () => {
  it('has the three published mailboxes on the doodoc.co.uk domain', () => {
    expect(COMPANY.emails.map(e => e.address)).toEqual(['info@doodoc.co.uk', 'hello@doodoc.co.uk', 'netzero@doodoc.co.uk'])
    expect(SUPPORT_EMAIL).toBe('hello@doodoc.co.uk')
  })
  it('uses a valid Companies House number and matching link', () => {
    expect(COMPANY.number).toMatch(/^\d{8}$/)
    expect(COMPANY.companiesHouse.endsWith(COMPANY.number)).toBe(true)
    expect(COMPANY.phoneTel).toBe(COMPANY.phone.replace(/\s/g, ''))
  })
  it('links only to routes, with no duplicates', () => {
    const all = [...EXPLORE, ...LEGAL].map(([r]) => r)
    expect(new Set(all).size).toBe(all.length)
    expect(all.every(r => r.startsWith('/'))).toBe(true)
  })
})
