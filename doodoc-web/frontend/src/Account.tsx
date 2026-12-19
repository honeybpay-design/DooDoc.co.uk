import { useEffect, useState } from 'react'
import DataControls from './DataControls'
import { PLAN_NAME, pounds, PRICE, type Plan } from './plans'
import { loginUrl, TIER_NAME, useSession } from './session'

type Account = {
  email: string | null; tier: string
  subscription: { plan: Plan; interval: 'month' | 'year'; status: string; current_period_end: string | null; cancel_at_period_end: boolean; access_until: string | null } | null
  invoices: { saved: number; limit: number | null }
}

const longDate = (iso: string | null) => iso && /^\d{4}-\d{2}-\d{2}$/.test(iso)
  ? new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(iso + 'T00:00:00Z')) : ''

/** The member's plan, renewal date and the Stripe Customer Portal (change plan, update card, cancel). */
export default function AccountPage() {
  const { session, failed, reload } = useSession()
  const [acct, setAcct] = useState<Account | null>(null)
  const [msg, setMsg] = useState('')
  const justPaid = typeof window !== 'undefined' && /checkout=success/.test(window.location.hash)

  useEffect(() => {
    if (!session?.signed_in) return
    fetch('/v1/account').then(r => r.ok ? r.json() : Promise.reject()).then(setAcct).catch(() => setMsg('Could not load your account. Please try again.'))
  }, [session?.signed_in])

  async function portal() {
    setMsg('')
    const res = await fetch('/v1/billing/portal', { method: 'POST' })
    if (!res.ok) { setMsg(res.status === 429 ? 'Too many attempts. Please wait a minute.' : 'We could not open the billing portal. Please try again.'); return }
    window.location.assign((await res.json()).url)
  }
  async function signOut() { await fetch('/v1/auth/logout', { method: 'POST' }); setAcct(null); reload() }

  if (failed) return <><h1>Your account</h1><p role="alert" className="error">Sorry, we could not check your sign-in just now. Please try again.</p></>
  if (!session) return <><h1>Your account</h1><p>Checking…</p></>
  if (!session.signed_in) return (
    <>
      <h1>Your account</h1>
      <p className="lead">Sign in to see your plan, renewal date and saved invoices.</p>
      {session.enabled
        ? <div className="acct-actions"><a className="btn btn-primary" href={loginUrl('/account')}>Sign in</a><a href="#/signup">Create an account</a></div>
        : <p>Accounts are not open yet. Everything free works without signing in.</p>}
    </>
  )

  const sub = acct?.subscription
  const tier = acct?.tier ?? session.tier
  return (
    <>
      <h1>Your account</h1>
      {justPaid && <p role="status" className="notice">Thank you. Your membership is active.</p>}
      <section className="card" aria-labelledby="acct-plan">
        <h2 id="acct-plan">Plan</h2>
        <p>Signed in as <strong>{session.email ?? 'your account'}</strong>.</p>
        <p className="big">{TIER_NAME[tier] ?? tier}</p>
        {sub && tier !== 'free' && (<>
          <p>{PLAN_NAME[sub.plan]} · {pounds(PRICE[sub.plan][sub.interval])} per {sub.interval}</p>
          {sub.cancel_at_period_end
            ? <p>Your membership will end on <strong>{longDate(sub.access_until)}</strong>. You keep full access until then, and it is not renewed.</p>
            : sub.status === 'past_due'
              ? <p role="alert" className="error">Your last payment failed. Update your payment details before <strong>{longDate(sub.access_until)}</strong> or your access will stop then.</p>
              : <p>Renews on <strong>{longDate(sub.current_period_end)}</strong>.</p>}
        </>)}
        {tier === 'free' && <p>You are on the Free plan. <a href="#/pricing">See membership options</a></p>}
        <div className="acct-actions">
          {sub && <button onClick={portal}>Manage or cancel your membership</button>}
          <button onClick={signOut}>Sign out</button>
        </div>
        <div aria-live="polite">{msg && <p role="alert" className="error">{msg}</p>}</div>
      </section>
      <section className="card" aria-labelledby="acct-inv">
        <h2 id="acct-inv">Saved invoices</h2>
        {acct
          ? <p>{acct.invoices.saved} saved{acct.invoices.limit === null ? ' (unlimited on your plan)' : tier === 'free' ? '' : ` of ${acct.invoices.limit}`}.
              {' '}<a href="#/invoices">Open the invoice builder</a></p>
          : <p>Loading…</p>}
        {tier === 'free' && <p className="hint">Saving invoices is part of Plus and Pro.</p>}
      </section>
      <DataControls paid={!!sub && sub.status !== 'canceled'}
        onErased={() => { fetch('/v1/account').then(r => r.ok ? r.json() : null).then(a => a && setAcct(a)) }}
        onDeleted={() => { setAcct(null); reload(); window.location.hash = '#/' }} />
    </>
  )
}
