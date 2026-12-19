import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SignIn from './SignIn'

describe('sign-in pages', () => {
  it('say there is no DooDoc password and that free tools need no account', () => {
    const out = renderToStaticMarkup(<SignIn />)
    expect(out).toContain('<h1>Sign in</h1>')
    expect(out).toContain('no password')
    expect(out).toContain('need no account')
    expect(out).not.toContain('not open yet')   // before the session loads we show "Checking…", never the closed message
  })
  it('have separate sign up and forgot password pages', () => {
    expect(renderToStaticMarkup(<SignIn mode="signup" />)).toContain('<h1>Create your account</h1>')
    expect(renderToStaticMarkup(<SignIn mode="forgot" />)).toContain('<h1>Forgot your password?</h1>')
  })
})
