import { useEffect, useState } from 'react'
import Calculator from './Calculator'
import Learn from './Learn'
import Pricing from './Pricing'
import Tools from './Tools'

const PAGES = { '/calculator': 'Tax estimate', '/learn': 'Learn', '/tools': 'Money tools', '/pricing': 'Membership' } as const
type Route = keyof typeof PAGES
const current = (): Route => (window.location.hash.slice(1) in PAGES ? (window.location.hash.slice(1) as Route) : '/calculator')

export default function App() {
  const [route, setRoute] = useState<Route>(current())
  useEffect(() => {
    const on = () => { setRoute(current()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return (
    <>
      <header><div className="wrap">
        <a className="brand" href="#/calculator"><img src="/logo-96.png" srcSet="/logo-96.png 1x, /logo-192.png 2x" width="40" height="40" alt="" /><span>DooDoc</span></a>
        <nav aria-label="Main">{(Object.keys(PAGES) as Route[]).map(r =>
          <a key={r} href={`#${r}`} aria-current={route === r ? 'page' : undefined}>{PAGES[r]}</a>)}</nav>
      </div></header>
      <main className="wrap">
        {route === '/calculator' && <Calculator />}
        {route === '/learn' && <Learn />}
        {route === '/tools' && <Tools />}
        {route === '/pricing' && <Pricing />}
        <aside className="notice">
          <strong>General information only, not tax advice.</strong> Estimates use 2026/27 rates for England, Wales and Northern Ireland
          (Scottish rates differ) and only the figures you enter. Check <a href="https://www.gov.uk/income-tax-rates">GOV.UK</a> or
          speak to a qualified tax adviser. Rates last checked against GOV.UK on 18 December 2026.
        </aside>
        <p className="privacy">Privacy: figures you enter are used only to give you an answer and are not stored. This site does not use cookies or tracking.</p>
      </main>
      <footer><div className="wrap">© DooDoc.co.uk · Honey-B2024 Ltd</div></footer>
    </>
  )
}
