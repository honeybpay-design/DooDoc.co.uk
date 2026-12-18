import { useEffect, useState } from 'react'
import { LEGAL_VERSION, PLAN_NAME, PRICE, keyInformation, pounds, type Interval, type Plan } from './plans'

const FEATURES: Record<Plan, string[]> = {
  standard: ['All core lessons: allowable expenses, Self Assessment dates, payments on account, tax reserve habit, emergency fund and budgeting', 'Official sources and a review date on every lesson', 'Everything in Free'],
  pro: ['Everything in Standard', 'Advanced lessons: Making Tax Digital for Income Tax and understanding your marginal rate', 'New advanced lessons as they are added'],
}

export default function Pricing() {
  const [interval, setInterval] = useState<Interval>('month')
  const [tier, setTier] = useState<string>('free')
  const [enabled, setEnabled] = useState<boolean | null>(null)
  const [canRestore, setCanRestore] = useState(false)
  const [email, setEmail] = useState('')
  const [restoreMsg, setRestoreMsg] = useState('')
  const [restoring, setRestoring] = useState(false)
  const [busy, setBusy] = useState('')
  const [consent, setConsent] = useState<Record<string, boolean>>({})
  const [msg, setMsg] = useState('')

  useEffect(() => {
    fetch('/v1/billing/status').then(r => r.json()).then(d => { setEnabled(d.enabled); setTier(d.tier); setCanRestore(!!d.restore) }).catch(() => setEnabled(false))
  }, [])

  async function go(path: string, body?: object) {
    setMsg('')
    const res = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined })
    if (res.status === 503) { setMsg('Membership is opening soon. Please check back shortly.'); return }
    if (res.status === 429) { setMsg('Too many attempts. Please wait a minute and try again.'); return }
    if (res.status === 401) { setMsg('We could not find a membership on this device.'); return }
    if (res.status === 409) { setMsg('You already have an active membership. Use "Manage or cancel your membership" to change plan.'); return }
    if (!res.ok) { setMsg('Sorry, something went wrong. Please try again.'); return }
    window.location.assign((await res.json()).url)
  }
  async function restore(e: React.FormEvent) {
    e.preventDefault()
    setRestoreMsg(''); setRestoring(true)
    try {
      const res = await fetch('/v1/billing/restore', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email }) })
      if (res.status === 422) setRestoreMsg('Please enter a valid email address.')
      else if (res.status === 429) setRestoreMsg('Too many attempts. Please wait a minute and try again.')
      else if (!res.ok) setRestoreMsg('Sorry, we could not send that right now. Please try again later.')
      else setRestoreMsg((await res.json()).message)
    } catch { setRestoreMsg('Sorry, we could not send that right now. Please try again later.') }
    finally { setRestoring(false) }
  }
  async function pick(plan: Plan) { setBusy(plan); try { await go('/v1/billing/checkout', { plan, interval, consent_immediate_access: true, legal_version: LEGAL_VERSION }) } finally { setBusy('') } }

  return (
    <>
      <h1>Membership</h1>
      <p className="lead">The tax estimate and money tools are free. Members unlock the full set of lessons.</p>
      {tier !== 'free' && (
        <section className="card"><h2>You are a {tier === 'pro' ? 'Pro' : 'Standard'} member</h2>
          <button onClick={() => go('/v1/billing/portal')}>Manage or cancel your membership</button></section>
      )}
      <div role="group" aria-label="Billing period" className="toggle">
        <button aria-pressed={interval === 'month'} onClick={() => setInterval('month')}>Monthly</button>
        <button aria-pressed={interval === 'year'} onClick={() => setInterval('year')}>Yearly <small>(2 months free)</small></button>
      </div>
      <div className="plans">
      {(['standard', 'pro'] as Plan[]).map(p => (
        <section key={p} className="card" aria-labelledby={`h-${p}`}>
          <h2 id={`h-${p}`}>{p === 'pro' ? 'Pro' : 'Standard'}</h2>
          <p className="big">{pounds(PRICE[p][interval])} <small>per {interval}</small></p>
          <ul>{FEATURES[p].map(f => <li key={f}>{f}</li>)}</ul>
          <aside className="keyinfo" aria-label={`Key information about the ${PLAN_NAME[p]} plan`}>
            <p>Key information before you subscribe</p>
            <ul>{keyInformation(p, interval).map(l => <li key={l}>{l}</li>)}</ul>
          </aside>
          <p className="hint">Read the <a href="#/terms">Terms</a>, <a href="#/refunds">refund policy</a>, <a href="#/privacy">privacy notice</a> and <a href="#/complaints">complaints process</a> before you pay.</p>
          <label className="consent" htmlFor={`consent-${p}`}>
            <input id={`consent-${p}`} type="checkbox" checked={!!consent[p]} onChange={e => setConsent({ ...consent, [p]: e.target.checked })} />
            <span>I want my membership to start straight away. I understand that once my access starts I lose my 14-day right to cancel.</span>
          </label>
          <button disabled={enabled !== true || busy !== '' || tier !== 'free' || !consent[p]} onClick={() => pick(p)}>
            {enabled === false ? 'Opening soon' : busy === p ? 'Opening checkout…' : `Choose ${p === 'pro' ? 'Pro' : 'Standard'}`}
          </button>
        </section>
      ))}
      </div>
      <div aria-live="polite">{msg && <p role="alert" className="error">{msg}</p>}</div>
      {canRestore && tier === 'free' && (
        <section className="card" aria-labelledby="restore-h">
          <h2 id="restore-h">Already a member?</h2>
          <p>Using a new device, or cleared your cookies? Enter the email you used to subscribe and we will send you a sign-in link.</p>
          <form onSubmit={restore} noValidate>
            <label htmlFor="restore-email">Email you subscribed with</label>
            <input id="restore-email" type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} />
            <button disabled={restoring || !email.trim()}>{restoring ? 'Sending…' : 'Email me a sign-in link'}</button>
          </form>
          <div aria-live="polite">{restoreMsg && <p role="status">{restoreMsg}</p>}</div>
        </section>
      )}
      <aside className="notice">
        Prices are in pounds sterling. We are not VAT registered, so no VAT is added. Payment is handled securely by Stripe, and
        we never see your card details. Memberships renew automatically until you cancel, and you can cancel at any time.
        General information only, not tax, legal or financial advice.
      </aside>
    </>
  )
}
