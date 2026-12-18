import { useState } from 'react'
import { gbp, parseAmount } from './money'

type Band = { band: string; rate: string; taxable: string; tax: string }
type Result = {
  profit: string; personal_allowance: string; taxable_income: string; income_tax: string
  class4_ni: string; total: string; monthly_set_aside: string; effective_rate_percent: string
  income_tax_bands: Band[]; assumptions: string[]; exclusions: string[]; tax_year: string; rule_version: string
}

export default function App() {
  const [revenue, setRevenue] = useState('')
  const [expenses, setExpenses] = useState('')
  const [result, setResult] = useState<Result | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setResult(null)
    const r = parseAmount(revenue)
    const x = parseAmount(expenses || '0')
    if (r === null || x === null) { setError('Enter amounts in pounds, for example 40000 or 40,000.50.'); return }
    setError(''); setBusy(true)
    try {
      const res = await fetch('/v1/tax/calculate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ revenue: r, expenses: x, tax_year: '2026/27' }),
      })
      if (!res.ok) throw new Error()
      setResult(await res.json())
    } catch { setError('Sorry, we could not calculate that. Please check the amounts and try again.') }
    finally { setBusy(false) }
  }

  return (
    <>
      <header><div className="wrap"><strong className="brand">DooDoc</strong><span>UK tax, made clear</span></div></header>
      <main className="wrap">
        <h1>How much tax should I set aside?</h1>
        <p className="lead">Estimate your 2026/27 Income Tax and Class 4 National Insurance as a sole trader, and see a monthly amount to put aside.</p>

        <form onSubmit={submit} noValidate>
          <label htmlFor="rev">Business income for the year (£)</label>
          <input id="rev" inputMode="decimal" autoComplete="off" value={revenue} onChange={e => setRevenue(e.target.value)} aria-describedby="rev-h" />
          <p id="rev-h" className="hint">Total you invoiced or were paid for your work, before expenses.</p>
          <label htmlFor="exp">Allowable business expenses (£)</label>
          <input id="exp" inputMode="decimal" autoComplete="off" value={expenses} onChange={e => setExpenses(e.target.value)} aria-describedby="exp-h" />
          <p id="exp-h" className="hint">Costs wholly and exclusively for your business. Leave blank if none.</p>
          <button disabled={busy}>{busy ? 'Calculating…' : 'Estimate my tax'}</button>
        </form>

        <div aria-live="polite">
          {error && <p role="alert" className="error">{error}</p>}
          {result && (
            <section className="result" aria-labelledby="res-h">
              <h2 id="res-h">Your estimate</h2>
              <p className="big">{gbp(result.monthly_set_aside)} <small>to set aside each month</small></p>
              <p>Estimated total for {result.tax_year}: <strong>{gbp(result.total)}</strong> ({result.effective_rate_percent}% of profit)</p>
              <table>
                <tbody>
                  <tr><th scope="row">Profit (income less expenses)</th><td>{gbp(result.profit)}</td></tr>
                  <tr><th scope="row">Personal Allowance</th><td>{gbp(result.personal_allowance)}</td></tr>
                  <tr><th scope="row">Taxable income</th><td>{gbp(result.taxable_income)}</td></tr>
                  {result.income_tax_bands.filter(b => Number(b.taxable) > 0).map(b => (
                    <tr key={b.band}><th scope="row">Income Tax – {b.band} rate ({Math.round(Number(b.rate) * 100)}% on {gbp(b.taxable)})</th><td>{gbp(b.tax)}</td></tr>
                  ))}
                  <tr><th scope="row">Income Tax total</th><td>{gbp(result.income_tax)}</td></tr>
                  <tr><th scope="row">Class 4 National Insurance</th><td>{gbp(result.class4_ni)}</td></tr>
                  <tr className="total"><th scope="row">Estimated total</th><td>{gbp(result.total)}</td></tr>
                </tbody>
              </table>
              <h3>Assumptions</h3><ul>{result.assumptions.map(a => <li key={a}>{a}</li>)}</ul>
              <h3>Not included</h3><ul>{result.exclusions.map(a => <li key={a}>{a}</li>)}</ul>
            </section>
          )}
        </div>

        <aside className="notice">
          <strong>This is an estimate, not tax advice or a tax return.</strong> It uses 2026/27 rates for England, Wales and Northern Ireland
          (Scottish rates differ) and only the figures you enter. Your actual liability depends on your full circumstances. Check
          the official rates on <a href="https://www.gov.uk/income-tax-rates">GOV.UK</a> and <a href="https://www.gov.uk/self-employed-national-insurance-rates">GOV.UK National Insurance</a>,
          or speak to a qualified tax adviser. Rates last checked against GOV.UK on 18 December 2026.
        </aside>
        <p className="privacy">Privacy: the figures you enter are used only to produce this estimate. They are not stored, and this site does not use cookies or tracking.</p>
      </main>
      <footer><div className="wrap">© DooDoc.co.uk · Honey-B2024 Ltd</div></footer>
    </>
  )
}
