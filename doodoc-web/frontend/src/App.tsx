import { useEffect, useState } from 'react'
import Calculator from './Calculator'
import Landing from './Landing'
import Legal, { type Doc } from './Legal'
import { WorkspaceFooter } from './Footer'
import Invoices from './Invoices'
import Learn from './Learn'
import Pricing from './Pricing'
import SignIn from './SignIn'
import Tools from './Tools'
import Updates from './Updates'
import { Overview, Shell } from './Workspace'

const WORKSPACE = ['/workspace', '/calculator', '/invoices', '/tax-to-grow', '/updates', '/learn', '/tools', '/pricing', '/signin'] as const
const LEGAL_ROUTES = ['/privacy', '/terms', '/refunds', '/complaints', '/accessibility'] as const
type Route = '/' | (typeof WORKSPACE)[number] | (typeof LEGAL_ROUTES)[number]
// Only "#/..." hashes are routes; plain "#id" hashes are in-page anchors on the landing page.
const current = (): Route => {
  const h = window.location.hash.slice(1)
  return ([...WORKSPACE, ...LEGAL_ROUTES] as readonly string[]).includes(h) ? (h as Route) : '/'
}

export default function App() {
  const [route, setRoute] = useState<Route>(current())
  useEffect(() => {
    const on = () => {
      const next = current()
      setRoute(next)
      if (window.location.hash.startsWith('#/')) window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])

  if (route === '/') return <Landing />
  return (
    <Shell route={route}>
      <div key={route} className="page-in">
      {route === '/workspace' && <Overview />}
      {route === '/calculator' && <Calculator />}
      {route === '/invoices' && <Invoices />}
      {route === '/tax-to-grow' && (
        <Learn track="tax-to-grow" title="Tax-To-Grow" back="← All articles"
          lead="Your free knowledge room: UK tax explained in plain English, and what you are entitled to if you have paid too much. Every article links to official GOV.UK sources and shows when it was last checked." />
      )}
      {route === '/updates' && <Updates />}
      {route === '/learn' && <Learn />}
      {(LEGAL_ROUTES as readonly string[]).includes(route) && <Legal doc={route.slice(1) as Doc} />}
      {route === '/tools' && <Tools />}
      {route === '/pricing' && <Pricing />}
      {route === '/signin' && <SignIn />}
      <aside className="notice">
        <strong>General information only, not tax advice.</strong> Estimates use 2026/27 rates for England, Wales and Northern Ireland
        (Scottish rates differ) and only the figures you enter. Check <a href="https://www.gov.uk/income-tax-rates">GOV.UK</a> or
        speak to a qualified tax adviser. Rates last checked against GOV.UK on 18 December 2026.
      </aside>
      <p className="privacy">Privacy: figures you enter are used only to give you an answer and are not stored. We use no analytics or advertising cookies and do not track you. Members get one essential cookie so the site remembers their membership.</p>
      <WorkspaceFooter />
      </div>
    </Shell>
  )
}
