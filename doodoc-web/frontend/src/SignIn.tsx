import { useEffect, useState } from 'react'

const NAME: Record<string, string> = { free: 'Free', standard: 'Standard', pro: 'Pro' }
type Status = { enabled: boolean; tier: string; restore: boolean }

/** Member sign-in. DooDoc has no passwords: members get a 20-minute link by email, and free tools need no account. */
export default function SignIn() {
  const [status, setStatus] = useState<Status | null>(null)
  const [failed, setFailed] = useState(false)
  const [email, setEmail] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  const load = () => fetch('/v1/billing/status').then(r => r.json()).then(setStatus).catch(() => setFailed(true))
  useEffect(() => { load() }, [])

  async function send(e: React.FormEvent) {
    e.preventDefault()
    setMsg(''); setBusy(true)
    try {
      const res = await fetch('/v1/billing/restore', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email }) })
      if (res.status === 422) setMsg('Please enter a valid email address.')
      else if (res.status === 429) setMsg('Too many attempts. Please wait a minute and try again.')
      else if (!res.ok) setMsg('Sorry, we could not send that right now. Please try again later.')
      else setMsg((await res.json()).message)
    } catch { setMsg('Sorry, we could not send that right now. Please try again later.') }
    finally { setBusy(false) }
  }
  async function signOut() {
    setMsg('')
    try {
      await fetch('/v1/billing/signout', { method: 'POST' })
      await load()
      setMsg('You are signed out on this device. Your membership itself is not cancelled.')
    } catch { setMsg('Sorry, we could not sign you out. Please try again.') }
  }

  return (
    <>
      <h1>Sign in</h1>
      <p className="lead">Members sign in with a link we email to them. There is no password to remember, and the tax estimate, money tools and free lessons need no account at all.</p>
      <div aria-live="polite">
        {failed && <p role="alert" className="error">Sorry, we could not check your sign-in just now. Please try again.</p>}
        {!status && !failed && <p>Checking…</p>}
        {status && status.tier !== 'free' && (
          <section className="card" aria-labelledby="si-h">
            <h2 id="si-h">You are signed in</h2>
            <p>This device has a <strong>{NAME[status.tier] ?? status.tier}</strong> membership.</p>
            <p><a href="#/pricing">Manage or cancel your membership</a></p>
            <button onClick={signOut}>Sign out on this device</button>
          </section>
        )}
        {status && status.tier === 'free' && status.restore && (
          <section className="card" aria-labelledby="si-h">
            <h2 id="si-h">Already a member?</h2>
            <p>Enter the email you subscribed with and we will send you a sign-in link. It works for 20 minutes.</p>
            <form onSubmit={send} noValidate>
              <label htmlFor="si-email">Email you subscribed with</label>
              <input id="si-email" type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} />
              <button disabled={busy || !email.trim()}>{busy ? 'Sending…' : 'Email me a sign-in link'}</button>
            </form>
            <p className="hint">Not a member yet? See <a href="#/pricing">Membership</a>.</p>
          </section>
        )}
        {status && status.tier === 'free' && !status.restore && (
          <section className="card" aria-labelledby="si-h">
            <h2 id="si-h">Member sign-in is not open yet</h2>
            <p>It opens together with membership. Until then everything free works without signing in.</p>
            <p><a href="#/calculator">Try the tax estimate</a> or <a href="#/learn">read the free lessons</a>.</p>
          </section>
        )}
        {msg && <p role="status">{msg}</p>}
      </div>
    </>
  )
}
