import { useEffect, useState } from 'react'
import Account from './Account'
import Calculator from './Calculator'
import Landing from './Landing'
import Legal, { type Doc } from './Legal'
import { WorkspaceFooter } from './Footer'
import Invoices from './Invoices'
import Learn from './Learn'
import Money from './MonthlySummary'
import Pricing from './Pricing'
import SignIn from './SignIn'
import TaxBack from './TaxBack'
import Tools from './Tools'
import { confirmLeave } from './unsaved'
import Updates from './Updates'
import { Overview, Shell } from './Workspace'

const WORKSPACE = ['/workspace', '/calculator', '/invoices', '/money', '/tax-back', '/tax-to-grow', '/updates', '/learn', '/tools', '/pricing', '/signin', '/signup', '/forgot', '/account'] as const
const LEGAL_ROUTES = ['/privacy', '/terms', '/refunds', '/complaints', '/accessibility'] as const
type Route = '/' | (typeof WORKSPACE)[number] | (typeof LEGAL_ROUTES)[number]
// Only "#/..." hashes are routes; plain "#id" hashes are in-page anchors on the landing page.
// "#/learn/<slug>" and "#/tax-to-grow/<slug>" open one lesson or article, so each has its own shareable, refresh-safe address.
export const parseHash = (hash: string): { route: Route; slug?: string } => {
  const [path] = hash.replace(/^#/, '').split('?')
  const [, first, second] = path.split('/')
  const route = ('/' + first) as string
  if (second && (route === '/learn' || route === '/tax-to-grow' || route === '/invoices') && /^[a-z0-9-]+$/.test(second)) return { route, slug: second } as { route: Route; slug: string }
  return { route: ([...WORKSPACE, ...LEGAL_ROUTES] as readonly string[]).includes(path) ? (path as Route) : '/' }
}
const current = () => parseHash(window.location.hash)

export default function App() {
  const [{ route, slug }, setLoc] = useState(current())
  useEffect(() => {
    let lastHash = window.location.hash
    const on = () => {
      if (window.location.hash !== lastHash && !confirmLeave()) {
        window.history.replaceState(null, '', lastHash || window.location.pathname)   // stay: put the address back without a new navigation
        return
      }
      lastHash = window.location.hash
      const next = current()
      setLoc(next)
      if (window.location.hash.startsWith('#/')) window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])

  if (route === '/') return <Landing />
  return (
    <Shell route={route}>
      <div key={route + (slug ?? '')} className="page-in">
      {route === '/workspace' && <Overview />}
      {route === '/calculator' && <Calculator />}
      {route === '/invoices' && <Invoices id={slug} />}
      {route === '/money' && <Money />}
      {route === '/tax-back' && <TaxBack />}
      {route === '/tax-to-grow' && (
        <Learn track="tax-to-grow" base="/tax-to-grow" slug={slug} title="Tax-To-Grow" back="← All articles"
          lead="Your free knowledge room: UK tax explained in plain English, and what you are entitled to if you have paid too much. Every article links to official GOV.UK sources and shows when it was last checked." />
      )}
      {route === '/updates' && <Updates />}
      {route === '/learn' && <Learn slug={slug} />}
      {(LEGAL_ROUTES as readonly string[]).includes(route) && <Legal doc={route.slice(1) as Doc} />}
      {route === '/tools' && <Tools />}
      {route === '/pricing' && <Pricing />}
      {route === '/signin' && <SignIn />}
      {route === '/signup' && <SignIn mode="signup" />}
      {route === '/forgot' && <SignIn mode="forgot" />}
      {route === '/account' && <Account />}
      <aside className="notice">
        <strong>General information only, not tax advice.</strong> Estimates use 2026/27 rates for England, Wales and Northern Ireland
        (Scottish rates differ) and only the figures you enter. Check <a href="https://www.gov.uk/income-tax-rates">GOV.UK</a> or
        speak to a qualified tax adviser. Rates last checked against GOV.UK on 18 December 2026.
      </aside>
      <p className="privacy">Privacy: figures you enter into the estimate and tools are used only to give you an answer and are not stored. Saved invoices, and the income and spending you add or import to your monthly summary, are stored in your account only if you are a member and choose to add them. We use no analytics or advertising cookies and do not track you. Signed-in members get one essential cookie so the site remembers them.</p>
      <WorkspaceFooter />
      </div>
    </Shell>
  )
}
