import { useEffect, useState } from 'react'

type Interval = 'month' | 'year'
type Plan = 'standard' | 'pro'
const PRICE: Record<Plan, Record<Interval, number>> = { standard: { month: 7, year: 70 }, pro: { month: 14, year: 140 } }
const FEATURES: Record<Plan, string[]> = {
  standard: ['All core lessons: allowable expenses, Self Assessment dates, payments on account, tax reserve habit, emergency fund and budgeting', 'Official sources and a review date on every lesson', 'Everything in Free'],
  pro: ['Everything in Standard', 'Advanced lessons: Making Tax Digital for Income Tax and understanding your marginal rate', 'New advanced lessons as they are added'],
}
const money = (n: number) => `£${n}`

export default function Pricing() {
  const [interval, setInterval] = useState<Interval>('month')
  const [tier, setTier] = useState<string>('free')
  const [enabled, setEnabled] = useState<boolean | null>(null)
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState('')

  useEffect(() => {
    fetch('/v1/billing/status').then(r => r.json()).then(d => { setEnabled(d.enabled); setTier(d.tier) }).catch(() => setEnabled(false))
  }, [])

  async function go(path: string, body?: object) {
    setMsg('')
    const res = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined })
    if (res.status === 503) { setMsg('Membership is opening soon. Please check back shortly.'); return }
    if (res.status === 429) { setMsg('Too many attempts. Please wait a minute and try again.'); return }
    if (res.status === 401) { setMsg('We could not find a membership on this device.'); return }
    if (!res.ok) { setMsg('Sorry, something went wrong. Please try again.'); return }
    window.location.assign((await res.json()).url)
  }
  async function pick(plan: Plan) { setBusy(plan); try { await go('/v1/billing/checkout', { plan, interval }) } finally { setBusy('') } }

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
      {(['standard', 'pro'] as Plan[]).map(p => (
        <section key={p} className="card" aria-labelledby={`h-${p}`}>
          <h2 id={`h-${p}`}>{p === 'pro' ? 'Pro' : 'Standard'}</h2>
          <p className="big">{money(PRICE[p][interval])} <small>per {interval}</small></p>
          <ul>{FEATURES[p].map(f => <li key={f}>{f}</li>)}</ul>
          <button disabled={enabled !== true || busy !== ''} onClick={() => pick(p)}>
            {enabled === false ? 'Opening soon' : busy === p ? 'Opening checkout…' : `Choose ${p === 'pro' ? 'Pro' : 'Standard'}`}
          </button>
        </section>
      ))}
      <div aria-live="polite">{msg && <p role="alert" className="error">{msg}</p>}</div>
      <aside className="notice">
        Prices are in pounds sterling. We are not VAT registered, so no VAT is added. Payment is handled securely by Stripe, and
        we never see your card details. Memberships renew automatically until you cancel, and you can cancel at any time.
        General information only, not tax, legal or financial advice.
      </aside>
    </>
  )
}
