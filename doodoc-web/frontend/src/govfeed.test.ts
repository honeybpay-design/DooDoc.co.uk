import { describe, expect, it } from 'vitest'
import { ago, isNew, safeGovUrl } from './govfeed'

const now = new Date(2026, 11, 18, 12, 0, 0)

describe('govfeed helpers', () => {
  it('only allows official GOV.UK links', () => {
    expect(safeGovUrl('https://www.gov.uk/government/news/x')).toBe(true)
    for (const bad of ['javascript:alert(1)', 'http://www.gov.uk/x', 'https://www.gov.uk.evil.example/', 'https://evil.example/https://www.gov.uk/', '']) {
      expect(safeGovUrl(bad)).toBe(false)
    }
  })
  it('flags announcements from the last 7 days as new', () => {
    expect(isNew('2026-12-16T12:00:00Z', now)).toBe(true)
    expect(isNew('2026-12-05T12:00:00Z', now)).toBe(false)
    expect(isNew('not a date', now)).toBe(false)
    expect(isNew('2027-03-01T00:00:00Z', now)).toBe(false)
  })
  it('describes how long ago in plain words', () => {
    expect(ago('2026-12-18T01:00:00Z', now)).toBe('Today')
    expect(ago('2026-12-17T10:00:00Z', now)).toBe('Yesterday')
    expect(ago('2026-12-14T10:00:00Z', now)).toBe('4 days ago')
    expect(ago('2026-10-05T10:00:00Z', now)).toBe('5 October 2026')
    expect(ago('garbage', now)).toBe('')
  })
})
