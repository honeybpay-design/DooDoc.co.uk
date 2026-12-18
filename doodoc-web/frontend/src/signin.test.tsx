import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SignIn from './SignIn'

describe('sign-in page', () => {
  it('explains there is no password and that free tools need no account', () => {
    const out = renderToStaticMarkup(<SignIn />)
    expect(out).toContain('<h1>Sign in</h1>')
    expect(out).toContain('no password')
    expect(out).toContain('need no account')
  })
})
