import { SiteFooter } from './Footer'
import { CountUp, css, useReveal } from './motion'
import { PRICE } from './plans'

const FEATURES = [
  { h: 'Tax estimate', p: 'Enter income and expenses to see your 2026/27 Income Tax and Class 4 National Insurance, line by line.', to: '/calculator' },
  { h: 'Monthly set-aside', p: 'Turn the bill into one number: how much to put away each month so January never hurts.', to: '/calculator' },
  { h: 'Tax-To-Grow knowledge room', p: 'Free, plain-English guides to the UK tax system, plus your rights and deadlines when you think you have overpaid tax.', to: '/tax-to-grow' },
  { h: 'Invoices and e-invoices', p: 'Create an invoice, save it as a PDF, or export a Peppol BIS 3.0 e-invoice file for customers who need one.', to: '/invoices' },
  { h: 'Plain-English lessons', p: 'Allowable expenses, payments on account, Making Tax Digital. Each lesson shows its sources and when it was last reviewed.', to: '/learn' },
  { h: 'Money tools', p: 'Tax reserve, savings goals, emergency fund and budget split planners that run in your browser.', to: '/tools' },
] as const

const STEPS = [
  { n: '1', h: 'Enter your figures', p: 'Business income and allowable expenses for the year. No account needed.' },
  { n: '2', h: 'See what to set aside', p: 'We show the estimated tax, the working, and a monthly amount.' },
  { n: '3', h: 'Learn and plan', p: 'Read the lessons behind the numbers and plan your savings with the money tools.' },
] as const

const FAQ = [
  { q: 'Is this tax advice?', a: 'No. DooDoc gives general information and estimates based only on the figures you enter. Check GOV.UK or speak to a qualified tax adviser before you rely on a number.' },
  { q: 'Who is it for?', a: 'Sole traders in England, Wales and Northern Ireland. Scottish rates differ and are not covered yet, and the estimate does not include things like student loans, other income or the High Income Child Benefit Charge.' },
  { q: 'Do you store what I enter?', a: 'No. Figures are used only to give you an answer. We use no analytics or advertising cookies and do not track you. After you subscribe, one essential cookie keeps you signed in as a member.' },
  { q: 'What is free and what is paid?', a: 'The tax estimate and money tools are free. Membership unlocks the full set of lessons. You can cancel at any time, and payments are handled securely by Stripe.' },
  { q: 'Is VAT added to the price?', a: 'No. We are not VAT registered, so the prices you see are the prices you pay.' },
] as const

// Real output of the tax engine for £40,000 profit, 2026/27 (checked 2026-12-18).
const SAMPLE = [['Profit', '£40,000.00'], ['Personal Allowance', '£12,570.00'], ['Income Tax', '£5,486.00'], ['Class 4 NI', '£1,645.80'], ['Estimated total', '£7,131.80']] as const

export default function Landing() {
  useReveal()
  return (
    <div className="lp">
      <a className="skip" href="#lp-main">Skip to content</a>
      <header className="lp-head"><div className="lp-wrap">
        <a className="lp-brand" href="#/"><img src="/logo-96.png" srcSet="/logo-96.png 1x, /logo-192.png 2x" width="40" height="40" alt="" /><span>DooDoc</span></a>
        <nav aria-label="Main">
          <a href="#features">Features</a>
          <a href="#how">How it works</a>
          <a href="#pricing">Pricing</a>
          <a href="#/updates">Updates</a>
          <a href="#faq">FAQ</a>
          <a href="#/signin">Sign in</a>
          <a className="btn btn-light" href="#/workspace">Open workspace</a>
        </nav>
      </div></header>

      <main id="lp-main" tabIndex={-1}>
        <section className="lp-hero"><div className="lp-wrap lp-hero-grid">
          <div>
            <p className="lp-eyebrow lp-anim" style={css({ "--i": 0 })}>For UK sole traders · 2026/27 rates</p>
            <h1 className="lp-anim" style={css({ "--i": 1 })}>Know what to set aside, and keep calm when the tax bill lands.</h1>
            <p className="lp-sub lp-anim" style={css({ "--i": 2 })}>DooDoc turns UK Self Assessment into plain English: a clear tax estimate, a monthly amount to save, and short lessons with official sources.</p>
            <div className="lp-cta lp-anim" style={css({ "--i": 3 })}>
              <a className="btn btn-primary" href="#/calculator">Estimate my tax</a>
              <a className="btn btn-ghost" href="#/learn">Browse lessons</a>
            </div>
            <ul className="lp-points lp-anim" style={css({ "--i": 4 })}>
              <li>Free tax estimate, no sign-up</li>
              <li>Nothing you enter is stored</li>
              <li>Every lesson cites GOV.UK</li>
            </ul>
          </div>
          <figure className="lp-preview" aria-label="Example estimate">
            <figcaption>Example estimate · £40,000 profit</figcaption>
            <p className="lp-big"><CountUp to={594.32} format={n => `£${n.toFixed(2)}`} /> <small>to set aside each month</small></p>
            <table><tbody>
              {SAMPLE.map(([k, v]) => <tr key={k}><th scope="row">{k}</th><td>{v}</td></tr>)}
            </tbody></table>
            <p className="hint">Illustration only. Run your own figures for a real estimate.</p>
          </figure>
        </div></section>

        <section id="features" className="lp-sec"><div className="lp-wrap">
          <h2 className="reveal">Everything for the money side of working for yourself</h2>
          <div className="lp-grid">
            {FEATURES.map((f, i) => (
              <a key={f.h} className="lp-card reveal" style={css({ "--d": `${i * 0.07}s` })} href={`#${f.to}`}><h3>{f.h}</h3><p>{f.p}</p><span aria-hidden="true">Open →</span></a>
            ))}
          </div>
        </div></section>

        <section id="how" className="lp-sec lp-alt"><div className="lp-wrap">
          <h2 className="reveal">How it works</h2>
          <ol className="lp-steps">
            {STEPS.map((s, i) => <li key={s.n} className="reveal" style={css({ "--d": `${i * 0.12}s` })}><span className="lp-n" aria-hidden="true">{s.n}</span><h3>{s.h}</h3><p>{s.p}</p></li>)}
          </ol>
        </div></section>

        <section id="pricing" className="lp-sec"><div className="lp-wrap">
          <h2 className="reveal">Simple pricing</h2>
          <p className="lp-lead">The estimate and money tools are free. Membership unlocks the lessons.</p>
          <div className="lp-grid lp-plans">
            <div className="lp-card reveal"><h3>Free</h3><p className="lp-price">£0</p>
              <ul><li>Tax estimate</li><li>Money tools</li><li>Invoices and e-invoices</li><li>Tax-To-Grow knowledge room</li><li>Free lessons</li></ul>
              <a className="btn btn-outline" href="#/workspace">Open workspace</a></div>
            {(['standard', 'pro'] as const).map(p => (
              <div key={p} className={`lp-card reveal${p === 'standard' ? ' lp-feature' : ''}`} style={css({ "--d": p === 'standard' ? '.1s' : '.2s' })}>
                <h3>{p === 'pro' ? 'Pro' : 'Standard'}{p === 'standard' && <span className="badge">Recommended</span>}</h3>
                <p className="lp-price">£{PRICE[p].month}<small> / month</small></p>
                <p className="hint">or £{PRICE[p].year} a year (2 months free)</p>
                <ul>
                  {p === 'standard'
                    ? <><li>All core lessons</li><li>Sources and review dates</li><li>Everything in Free</li></>
                    : <><li>Everything in Standard</li><li>Advanced lessons, including Making Tax Digital</li><li>New lessons as they arrive</li></>}
                </ul>
                <a className="btn btn-primary" href="#/pricing">Choose {p === 'pro' ? 'Pro' : 'Standard'}</a>
              </div>
            ))}
          </div>
          <p className="hint">Prices in pounds sterling, no VAT added. Renews automatically until you cancel; cancel at any time.</p>
        </div></section>

        <section id="faq" className="lp-sec lp-alt"><div className="lp-wrap lp-narrow">
          <h2 className="reveal">Questions</h2>
          {FAQ.map(f => <details key={f.q}><summary>{f.q}</summary><p>{f.a}</p></details>)}
        </div></section>

        <section className="lp-final"><div className="lp-wrap">
          <h2 className="reveal">Find out what to put aside in two minutes</h2>
          <a className="btn btn-primary" href="#/calculator">Estimate my tax</a>
        </div></section>
      </main>

      <SiteFooter />
    </div>
  )
}
