import { useState } from 'react'
import { gbp, parseAmount } from './money'

type Band = { band: string; rate: string; taxable: string; tax: string }
type Result = {
  profit: string; loss?: string; personal_allowance: string; taxable_income: string; income_tax: string
  class4_ni: string; total: string; monthly_set_aside: string; effective_rate_percent: string
  income_tax_bands: Band[]; assumptions: string[]; exclusions: string[]; tax_year: string
}

export default function Calculator() {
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
      if (res.status === 429) throw new Error('rate')
      if (!res.ok) throw new Error('fail')
      setResult(await res.json())
    } catch (err) {
      setError((err as Error).message === 'rate'
        ? 'Too many requests just now. Please wait a minute and try again.'
        : 'Sorry, we could not calculate that. Please check the amounts and try again.')
    } finally { setBusy(false) }
  }

  return (
    <>
      <h1>How much tax should I set aside?</h1>
      <p className="lead">Estimate your 2026/27 Income Tax and Class 4 National Insurance as a sole trader, and see a monthly amount to put aside.</p>
      <div className="calc-grid">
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
        {!result && !error && (
          <section className="card calc-empty">
            <h2>Your estimate will appear here</h2>
            <p>Enter your income and expenses, then choose <strong>Estimate my tax</strong>. You will see the total, a monthly amount to put aside, and the working line by line.</p>
          </section>
        )}
        {result && (
          <section className="card" aria-labelledby="res-h">
            <h2 id="res-h">Your estimate</h2>
            {Number(result.loss) > 0 && <LossNotice loss={result.loss!} />}
            <p className="big">{gbp(result.monthly_set_aside)} <small>to set aside each month</small></p>
            <p>Estimated total for {result.tax_year}: <strong>{gbp(result.total)}</strong> ({result.effective_rate_percent}% of profit)</p>
            <Split profit={Number(result.profit)} incomeTax={Number(result.income_tax)} ni={Number(result.class4_ni)} />
            <table><tbody>
              <tr><th scope="row">Profit (income less expenses)</th><td>{gbp(result.profit)}</td></tr>
              <tr><th scope="row">Personal Allowance</th><td>{gbp(result.personal_allowance)}</td></tr>
              <tr><th scope="row">Taxable income</th><td>{gbp(result.taxable_income)}</td></tr>
              {result.income_tax_bands.filter(b => Number(b.taxable) > 0).map(b => (
                <tr key={b.band}><th scope="row">Income Tax – {b.band} rate ({Math.round(Number(b.rate) * 100)}% on {gbp(b.taxable)})</th><td>{gbp(b.tax)}</td></tr>
              ))}
              <tr><th scope="row">Income Tax total</th><td>{gbp(result.income_tax)}</td></tr>
              <tr><th scope="row">Class 4 National Insurance</th><td>{gbp(result.class4_ni)}</td></tr>
              <tr className="total"><th scope="row">Estimated total</th><td>{gbp(result.total)}</td></tr>
            </tbody></table>
            <h3>Assumptions</h3><ul>{result.assumptions.map(a => <li key={a}>{a}</li>)}</ul>
            <h3>Not included</h3><ul>{result.exclusions.map(a => <li key={a}>{a}</li>)}</ul>
            <p><a href="#/learn">Learn how Self Assessment dates and payments on account work →</a></p>
          </section>
        )}
      </div>
      </div>
    </>
  )
}

/** Shown when expenses are higher than income. Explains the position in plain English without inventing any figures. */
export function LossNotice({ loss }: { loss: string }) {
  return (
    <div className="notice" role="status">
      <strong>Your expenses are {gbp(loss)} more than your income, so you have a loss this year.</strong>
      <p>No Income Tax or Class 4 National Insurance is due on a loss, so the estimate below is £0.</p>
      <p>You may be able to carry the loss forward against future profits of the same trade. Other reliefs may also apply, and the rules depend on your circumstances, so check GOV.UK or ask an adviser. Keep your income and expense records for the year.</p>
    </div>
  )
}

/** Where the profit goes: a bar for sighted users; the same numbers are in the table below and in this legend. */
export function Split({ profit, incomeTax, ni }: { profit: number; incomeTax: number; ni: number }) {
  if (!(profit > 0)) return null
  const pct = (n: number) => `${Math.max(0, Math.min(100, (n / profit) * 100))}%`
  const keep = Math.max(profit - incomeTax - ni, 0)
  return (
    <div className="split-wrap">
      <div className="split" aria-hidden="true">
        <span className="split-tax" style={{ width: pct(incomeTax) }} />
        <span className="split-ni" style={{ width: pct(ni) }} />
        <span className="split-keep" style={{ width: pct(keep) }} />
      </div>
      <ul className="split-key">
        <li><i className="dot tax" aria-hidden="true" />Income Tax {gbp(String(incomeTax))}</li>
        <li><i className="dot ni" aria-hidden="true" />Class 4 NI {gbp(String(ni))}</li>
        <li><i className="dot keep" aria-hidden="true" />Left after this tax {gbp(String(keep))}</li>
      </ul>
    </div>
  )
}
