import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { EXPLORE, LEGAL } from './company'
import { fill, TEXTS } from './legal/fill'
import { Markdown, safeHref } from './markdown'
import { LEGAL_VERSION, PRICE, keyInformation, monthlyEquivalent, pounds } from './plans'

const html = (md: string) => renderToStaticMarkup(<Markdown source={md} />)

describe('markdown renderer', () => {
  it('renders headings, bold, lists, links and callouts', () => {
    const out = html('# Title\n\nSome **bold** and [a link](https://example.com).\n\n- one\n- two\n\n> **Key**\n> - point')
    expect(out).toContain('<h1>Title</h1>')
    expect(out).toContain('<strong>bold</strong>')
    expect(out).toContain('<ul><li>one</li><li>two</li></ul>')
    expect(out).toContain('rel="noopener noreferrer"')
    expect(out).toContain('class="keyinfo"')
  })
  it('never lets text become markup', () => {
    expect(html('<script>alert(1)</script> **<b>x</b>**')).not.toContain('<script>')
  })
  it('only allows safe link targets', () => {
    expect(safeHref('javascript:alert(1)')).toBeNull()
    expect(safeHref('data:text/html,x')).toBeNull()
    expect(safeHref('http://insecure.example')).toBeNull()
    expect(safeHref('#/terms')).toBe('#/terms')
    expect(safeHref('mailto:a@b.co')).toBe('mailto:a@b.co')
    expect(html('[x](javascript:alert(1))')).not.toContain('href')
  })
})

describe('legal texts', () => {
  const all = Object.entries(TEXTS).map(([k, v]) => [k, fill(v)] as const)
  it('have every placeholder filled in', () => {
    for (const [name, text] of all) expect(text, name).not.toMatch(/\{\{\w+\}\}|\[TO COMPLETE/)
  })
  it('carry the version and company identity', () => {
    for (const [name, text] of all) expect(text, name).toContain(LEGAL_VERSION)
    const terms = fill(TEXTS.terms)
    expect(terms).toContain('Honey-B2024 Ltd')
    expect(terms).toContain('15744305')
    expect(terms).toContain('hello@doodoc.co.uk')
  })
  it('state the real prices and monthly equivalents', () => {
    const terms = fill(TEXTS.terms)
    for (const p of ['standard', 'pro'] as const) {
      expect(terms).toContain(`${pounds(PRICE[p].month)} a month`)
      expect(terms).toContain(`${pounds(PRICE[p].year)} a year`)
      expect(terms).toContain(`${pounds(monthlyEquivalent(p))} a month`)
    }
  })
  it('link only to pages that exist', () => {
    const routes = new Set([...EXPLORE, ...LEGAL].map(([r]) => `#${r}`))
    for (const [name, text] of all) {
      for (const m of text.matchAll(/\]\((#\/[^)]*)\)/g)) expect(routes.has(m[1]), `${name}: ${m[1]}`).toBe(true)
    }
  })
  it('give a Data Protection Officer contact, because the ICO registration names one', () => {
    const text = fill(TEXTS.privacy)
    expect(text).toContain('Data Protection Officer (DPO)')
    expect(text).toContain('info@doodoc.co.uk')
  })
  it('promise the same reminder timings the code sends', () => {
    const terms = fill(TEXTS.terms)
    expect(terms).toContain('between 7 and 14 days before')
    expect(terms).toContain('30 to 45 days before')
    expect(keyInformation('standard', 'year').join(' ')).toContain('30 to 45 days before')
    expect(keyInformation('standard', 'month').join(' ')).toContain('between 7 and 14 days before')
  })
})

describe('key information beside the Subscribe button', () => {
  it('covers what the subscription rules require', () => {
    const text = keyInformation('pro', 'year').join(' ')
    expect(text).toContain('renews automatically')
    expect(text).toContain('£140 every year')
    expect(text).toContain('£11.67 a month')
    expect(text).toContain('no minimum period')
    expect(text).toContain('Manage or cancel your membership')
    expect(text).toContain('new 14-day right to cancel')
    expect(text).toContain('30 days')
  })
  it('only shows a monthly equivalent for non-monthly plans', () => {
    expect(keyInformation('standard', 'month').join(' ')).not.toContain('That is')
    expect(keyInformation('standard', 'year').join(' ')).toContain('That is £5.83 a month')
  })
})
