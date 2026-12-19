import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import DataControls, { REAUTH_URL, SignInAgain, needsSignIn } from './DataControls'

const render = (paid: boolean) => renderToStaticMarkup(<DataControls paid={paid} onErased={() => {}} onDeleted={() => {}} />)

describe('your data controls', () => {
  it('offers both downloads as real links the browser can save', () => {
    const out = render(false)
    expect(out).toContain('href="/v1/account/export"'); expect(out).toContain('href="/v1/account/export/transactions.csv"'); expect(out).toContain('download')
  })
  it('keeps both destructive buttons disabled until the word is typed', () => {
    const out = render(false)
    expect(out).toMatch(/<button[^>]*disabled=""[^>]*>Erase my data/); expect(out).toMatch(/<button[^>]*disabled=""[^>]*>Delete my account/)
  })
  it('tells a paying member the membership ends at once with no automatic refund, and a free member nothing about billing', () => {
    expect(render(true)).toContain('Your paid membership ends immediately')
    expect(render(true)).toContain('Nothing is refunded automatically')
    expect(render(false)).not.toContain('paid membership ends')
  })
  it('is honest about what is kept and about the Microsoft sign-in', () => {
    const out = render(false)
    expect(out).toContain('6 years'); expect(out).toContain('contains no income, spending, invoice or document details'); expect(out).toContain('held by Microsoft')
  })
  it('sends a member with an old sign-in to the provider with a forced password check, then back to the Account page', () => {
    expect(REAUTH_URL).toBe('/v1/auth/login?reauth=1&next=%2Faccount')
    const out = renderToStaticMarkup(<SignInAgain />)
    expect(out).toContain('please sign in again'); expect(out).toContain(`href="${REAUTH_URL.replace('&', '&amp;')}"`)   // HTML writes & as &amp;; expect(out).toContain('role="alert"')
  })
  it('recognises only the server\'s re-sign-in answer, not other errors', () => {
    expect(needsSignIn({ detail: { code: 'reauth_required' } })).toBe(true)
    expect(needsSignIn({ detail: 'Type DELETE to confirm.' })).toBe(false); expect(needsSignIn({})).toBe(false); expect(needsSignIn(null)).toBe(false)
  })
  it('shows no sign-in prompt until one is needed', () => { expect(render(false)).not.toContain('please sign in again') })
})
