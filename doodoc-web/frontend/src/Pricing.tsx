import { useEffect, useState } from 'react'
import { COMPARISON, LEGAL_VERSION, PLAN_NAME, PLUS_INVOICE_LIMIT, PRICE, keyInformation, pounds, type Interval, type Plan } from './plans'
import { loginUrl, useSession } from './session'

const FEATURES: Record<Plan, string[]> = {
  standard: ['All 9 lessons: allowable expenses, Self Assessment dates, payments on account, tax reserve habit, emergency fund and budgeting, Making Tax Digital and your marginal rate',
    `Save your invoices (up to ${PLUS_INVOICE_LIMIT}), edit them and mark them sent or paid`, 'Official sources and a review date on every lesson', 'Everything in Free'],
  pro: ['Everything in Plus', 'Unlimited saved invoices'],
}
const FREE_FEATURES = ['Tax estimate for 2026/27', 'Money tools: tax reserve, savings goals, emergency fund and budget', '2 free lessons and the Tax-To-Grow articles',
  'Invoice builder with print, PDF and e-invoice download (invoices are not saved)']

export default function Pricing() {
  const [interval, setInterval] = useState<Interval>('month')
  const [enabled, setEnabled] = useState<boolean | null>(null)
  const { session } = useSession()
  const [busy, setBusy] = useState('')
  const [consent, setConsent] = useState<Record<string, boolean>>({})
  const [msg, setMsg] = useState('')
  const tier = session?.tier ?? 'free'
  const signedIn = !!session?.signed_in

  useEffect(() => {
    fetch('/v1/billing/status').then(r => r.json()).then(d => setEnabled(d.enabled)).catch(() => setEnabled(false))
  }, [])

  async function go(path: string, body?: object) {
    setMsg('')
    const res = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined })
    if (res.status === 503) { setMsg('Membership is opening soon. Please check back shortly.'); return }
    if (res.status === 429) { setMsg('Too many attempts. Please wait a minute and try again.'); return }
    if (res.status === 401) { setMsg('Please sign in first.'); return }
    if (res.status === 404) { setMsg('There is no membership to manage yet.'); return }
    if (res.status === 409) { setMsg('You already have an active membership. Use "Manage or cancel your membership" to change plan.'); return }
    if (!res.ok) { setMsg('Sorry, something went wrong. Please try again.'); return }
    window.location.assign((await res.json()).url)
  }
  async function pick(plan: Plan) { setBusy(plan); try { await go('/v1/billing/checkout', { plan, interval, consent_immediate_access: true, legal_version: LEGAL_VERSION }) } finally { setBusy('') } }

  return (
    <>
      <h1>Membership</h1>
      <p className="lead">The tax estimate, money tools and two lessons are free. Members unlock every lesson and can save their invoices.</p>
      {tier !== 'free' && (
        <section className="card"><h2>You are a {tier === 'pro' ? 'Pro' : 'Plus'} member</h2>
          <p><a href="#/account">See your plan and renewal date</a></p>
          <button onClick={() => go('/v1/billing/portal')}>Manage or cancel your membership</button></section>
      )}
      <div role="group" aria-label="Billing period" className="toggle">
        <button aria-pressed={interval === 'month'} onClick={() => setInterval('month')}>Monthly</button>
        <button aria-pressed={interval === 'year'} onClick={() => setInterval('year')}>Yearly <small>(2 months free)</small></button>
      </div>
      <div className="plans">
        <section className="card" aria-labelledby="h-free">
          <h2 id="h-free">Free</h2>
          <p className="big">£0 <small>forever</small></p>
          <ul>{FREE_FEATURES.map(f => <li key={f}>{f}</li>)}</ul>
          <p className="hint">No account needed for the free tools.</p>
          <a className="btn btn-primary" href="#/calculator">Use the free tools</a>
        </section>
        {(['standard', 'pro'] as Plan[]).map(p => (
          <section key={p} className="card" aria-labelledby={`h-${p}`}>
            <h2 id={`h-${p}`}>{PLAN_NAME[p]}</h2>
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
            {session && !signedIn && enabled !== false
              ? <a className="btn btn-primary" href={loginUrl('/pricing', 'signup')}>Sign in or create an account to choose {PLAN_NAME[p]}</a>
              : <button disabled={enabled !== true || busy !== '' || tier !== 'free' || !consent[p]} onClick={() => pick(p)}>
                  {enabled === false ? 'Opening soon' : busy === p ? 'Opening checkout…' : `Choose ${PLAN_NAME[p]}`}
                </button>}
          </section>
        ))}
      </div>
      <div aria-live="polite">{msg && <p role="alert" className="error">{msg}</p>}</div>

      <h2>Compare plans</h2>
      <div className="table-wrap">
        <table className="compare">
          <caption className="sr-only">What each plan includes</caption>
          <thead><tr><th scope="col">Feature</th><th scope="col">Free</th><th scope="col">Plus</th><th scope="col">Pro</th></tr></thead>
          <tbody>
            {COMPARISON.map(r => <tr key={r.feature}><th scope="row">{r.feature}</th><td>{r.free}</td><td>{r.standard}</td><td>{r.pro}</td></tr>)}
            <tr><th scope="row">Price</th><td>£0</td><td>{pounds(PRICE.standard[interval])} per {interval}</td><td>{pounds(PRICE.pro[interval])} per {interval}</td></tr>
          </tbody>
        </table>
      </div>

      <aside className="notice">
        Prices are in pounds sterling. We are not VAT registered, so no VAT is added. Payment is handled securely by Stripe, and
        we never see your card details. Memberships renew automatically until you cancel, and you can cancel at any time.
        General information only, not tax, legal or financial advice.
      </aside>
    </>
  )
}
