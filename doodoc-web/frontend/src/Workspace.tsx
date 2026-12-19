import { useEffect, useState, type ReactNode } from 'react'
import { longDate, upcoming } from './dates'
import { LatestUpdates } from './Updates'
import { useSession } from './session'

export const WORKSPACE_NAV = [
  ['/workspace', 'Overview'],
  ['/calculator', 'Tax estimate'],
  ['/invoices', 'Invoices'],
  ['/money', 'Money summary'],
  ['/tax-back', 'Tax you can claim back'],
  ['/tax-to-grow', 'Tax-To-Grow'],
  ['/updates', 'Updates'],
  ['/learn', 'Learn'],
  ['/tools', 'Money tools'],
  ['/pricing', 'Membership'],
] as const

const TIER: Record<string, string> = { free: 'Free', standard: 'Plus', pro: 'Pro' }
type Lesson = { slug: string; title: string; summary: string; tier: string; minutes: number; locked: boolean }

function useMembership() {
  return useSession().session?.tier ?? null
}

/** App shell: sidebar navigation around every tool. Free tools need no account. */
export function Shell({ route, children }: { route: string; children: ReactNode }) {
  const { session } = useSession()
  const tier = session?.tier ?? null
  useEffect(() => {
    document.querySelector('.ws-side nav a[aria-current]')?.scrollIntoView({ inline: 'center', block: 'nearest' })
  }, [route])
  return (
    <div className="ws">
      <a className="skip" href="#ws-main">Skip to content</a>
      <aside className="ws-side">
        <a className="ws-brand" href="#/">
          <img src="/logo-96.png" srcSet="/logo-96.png 1x, /logo-192.png 2x" width="36" height="36" alt="" /><span>DooDoc</span>
        </a>
        <nav aria-label="Workspace">
          {WORKSPACE_NAV.map(([r, label]) => (
            <a key={r} href={`#${r}`} aria-current={route === r ? 'page' : undefined}>{label}</a>
          ))}
        </nav>
        <div className="ws-plan">
          <span className="ws-plan-label">Your plan</span>
          <strong>{tier ? TIER[tier] ?? tier : '…'}</strong>
          {tier === 'free' && <a href="#/pricing">Unlock all lessons →</a>}
          <a href="#/account">{session?.signed_in ? 'Account' : 'Sign in'}</a>
        </div>
        <a className="ws-home" href="#/">← Back to home page</a>
      </aside>
      <main id="ws-main" tabIndex={-1} className="ws-main">{children}</main>
    </div>
  )
}

export function Overview() {
  const tier = useMembership()
  const [lessons, setLessons] = useState<Lesson[] | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    fetch('/v1/academy/lessons?track=core').then(r => r.json()).then(d => setLessons(d.lessons)).catch(() => setFailed(true))
  }, [])

  const dates = upcoming(new Date(), 3)
  const next = dates[0]
  const open = lessons?.filter(l => !l.locked) ?? []
  const hasLocked = (lessons?.length ?? 0) > open.length

  return (
    <>
      <h1>Your workspace</h1>
      <p className="lead">Everything for the self-employed money side in one place. The tax estimate and money tools store nothing you type; members can save invoices and keep a monthly income and spending summary.</p>

      <section aria-label="At a glance" className="ws-tiles">
        <div className="ws-tile">
          <span className="ws-k">Membership</span>
          <strong className="ws-v">{tier ? TIER[tier] ?? tier : '…'}</strong>
          <a href="#/pricing">{tier === 'free' ? 'See membership options' : 'Manage membership'}</a>
        </div>
        <div className="ws-tile">
          <span className="ws-k">Lessons you can open</span>
          <strong className="ws-v">{lessons ? `${open.length} of ${lessons.length}` : failed ? '–' : '…'}</strong>
          <a href="#/learn">Go to Learn</a>
        </div>
        <div className="ws-tile">
          <span className="ws-k">Next key date</span>
          <strong className="ws-v">{next ? (next.days === 0 ? 'Today' : `${next.days} day${next.days === 1 ? '' : 's'}`) : '–'}</strong>
          <span>{next ? `${next.title}, ${longDate(next.date)}` : 'No dates to show'}</span>
        </div>
      </section>

      <h2 className="ws-h">Start here</h2>
      <div className="ws-actions">
        <a className="ws-action" href="#/calculator">
          <strong>Estimate my tax</strong>
          <span>2026/27 Income Tax and Class 4 NI, with a monthly amount to put aside.</span>
        </a>
        <a className="ws-action" href="#/tax-to-grow">
          <strong>Tax-To-Grow knowledge room</strong>
          <span>UK tax made simple, and your rights if you have paid too much tax. Free to read.</span>
        </a>
        <a className="ws-action" href="#/invoices">
          <strong>Send an invoice</strong>
          <span>Create an invoice, save it as a PDF, or download an e-invoice (UBL XML).</span>
        </a>
        <a className="ws-action" href="#/tools">
          <strong>Plan my money</strong>
          <span>Tax reserve, savings goals, emergency fund and a simple budget split.</span>
        </a>
        <a className="ws-action" href="#/learn">
          <strong>Learn the basics</strong>
          <span>Plain-English lessons, each with official sources and a review date.</span>
        </a>
      </div>

      <div className="ws-cols">
        <section aria-labelledby="ws-dates">
          <h2 className="ws-h" id="ws-dates">Key dates</h2>
          <ul className="ws-list">
            {dates.map(d => (
              <li key={d.date}>
                <span className="ws-when"><strong>{longDate(d.date)}</strong><small>{d.days === 0 ? 'today' : `in ${d.days} day${d.days === 1 ? '' : 's'}`}</small></span>
                <span><strong>{d.title}</strong><br />{d.detail}</span>
              </li>
            ))}
          </ul>
          <p className="hint">Dates for sole traders on Self Assessment. Confirm yours on <a href="https://www.gov.uk/self-assessment-tax-returns/deadlines" target="_blank" rel="noopener noreferrer">GOV.UK</a>.</p>
        </section>

        <LatestUpdates />

        <section aria-labelledby="ws-learn">
          <h2 className="ws-h" id="ws-learn">Keep learning</h2>
          {failed && <p role="alert" className="error">Could not load lessons.</p>}
          <ul className="ws-list">
            {open.slice(0, 4).map(l => (
              <li key={l.slug}>
                <span className="ws-when"><span className={`badge ${l.tier}`}>{TIER[l.tier]}</span><small>{l.minutes} min</small></span>
                <span><strong>{l.title}</strong><br />{l.summary}</span>
              </li>
            ))}
          </ul>
          <p><a href="#/learn">All lessons →</a></p>
          {hasLocked && tier === 'free' && (
            <div className="ws-upsell"><strong>More lessons for members</strong>
              <span>Plus unlocks the core set, Pro adds the advanced lessons.</span>
              <a className="btn btn-primary" href="#/pricing">See membership</a></div>
          )}
        </section>
      </div>
    </>
  )
}
