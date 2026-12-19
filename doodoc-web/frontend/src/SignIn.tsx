import { loginUrl, TIER_NAME, useSession } from './session'

export type Mode = 'signin' | 'signup' | 'forgot'

/** Sign in, create an account, or reset a password. DooDoc has no password of its own: Microsoft Entra External ID hosts
 * all three screens, so DooDoc never sees or stores a password. Free tools need no account. */
export default function SignIn({ mode = 'signin' }: { mode?: Mode }) {
  const { session, failed, reload } = useSession()
  const failedLogin = typeof window !== 'undefined' && /[?&]error=failed/.test(window.location.hash)
  const next = (typeof window !== 'undefined' && /[?&]next=([a-z-]+)/.exec(window.location.hash)?.[1]) || 'account'

  async function signOut() {
    await fetch('/v1/auth/logout', { method: 'POST' })
    reload()
  }

  return (
    <>
      <h1>{mode === 'signup' ? 'Create your account' : mode === 'forgot' ? 'Forgot your password?' : 'Sign in'}</h1>
      <p className="lead">An account lets you buy a membership and keep your saved invoices. There is no password to remember on DooDoc itself: sign-in is handled securely by Microsoft Entra. The tax estimate, money tools and free lessons need no account at all.</p>
      <div aria-live="polite">
        {failed && <p role="alert" className="error">Sorry, we could not check your sign-in just now. Please try again.</p>}
        {failedLogin && <p role="alert" className="error">Sign-in did not complete. Please try again. If it keeps happening, email us.</p>}
        {!session && !failed && <p>Checking…</p>}
        {session?.signed_in && (
          <section className="card" aria-labelledby="si-h">
            <h2 id="si-h">You are signed in</h2>
            <p>Signed in as <strong>{session.email ?? 'your account'}</strong>. Plan: <strong>{TIER_NAME[session.tier] ?? session.tier}</strong>.</p>
            <div className="acct-actions">
              <a className="btn btn-primary" href="#/account">Go to your account</a>
              <button onClick={signOut}>Sign out</button>
            </div>
          </section>
        )}
        {session && !session.signed_in && !session.enabled && (
          <section className="card" aria-labelledby="si-h">
            <h2 id="si-h">Accounts are not open yet</h2>
            <p>Sign-in opens together with membership. Until then everything free works without signing in.</p>
            <p><a href="#/calculator">Try the tax estimate</a> or <a href="#/learn">read the free lessons</a>.</p>
          </section>
        )}
        {session && !session.signed_in && session.enabled && mode === 'forgot' && (
          <section className="card" aria-labelledby="si-h">
            <h2 id="si-h">Reset it on the sign-in page</h2>
            <p>Choose <strong>Sign in</strong>, then <strong>Forgot your password?</strong> on the Microsoft sign-in page. We will email you a code so you can choose a new password.</p>
            <a className="btn btn-primary" href={loginUrl(`/${next}`)}>Go to sign in</a>
          </section>
        )}
        {session && !session.signed_in && session.enabled && mode !== 'forgot' && (
          <section className="card" aria-labelledby="si-h">
            <h2 id="si-h">{mode === 'signup' ? 'New to DooDoc?' : 'Welcome back'}</h2>
            <div className="acct-actions">
              <a className="btn btn-primary" href={loginUrl(`/${next}`, mode)}>{mode === 'signup' ? 'Create account' : 'Sign in'}</a>
              {mode === 'signup'
                ? <a href="#/signin">Already have an account? Sign in</a>
                : <a href="#/signup">New here? Create an account</a>}
            </div>
            {mode === 'signin' && <p className="hint"><a href="#/forgot">Forgot your password?</a></p>}
            <p className="hint">By creating an account you agree to the <a href="#/terms">Terms</a>. See our <a href="#/privacy">privacy notice</a>.</p>
          </section>
        )}
      </div>
    </>
  )
}
