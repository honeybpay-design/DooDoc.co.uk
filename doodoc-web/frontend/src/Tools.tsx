import { useState } from 'react'
import { gbp, parseAmount } from './money'
import { amountError, budgetSplit, emergencyFund, monthsError, monthsToGoal, savingsPlan, taxReserve, toPence } from './planners'

const P = (v: string) => { const a = parseAmount(v || '0'); return a === null ? null : toPence(a) }
const pounds = (p: number) => gbp(p / 100)
const N = (v: string) => (/^\d{1,3}$/.test(v) ? Number(v) : null)

/** A labelled input. A validation message is announced (role=alert) and linked to the input with aria-describedby. */
export function Field(props: { id: string; label: string; value: string; set: (v: string) => void; hint?: string; error?: string | null }) {
  const described = [props.hint && `${props.id}-h`, props.error && `${props.id}-e`].filter(Boolean).join(' ') || undefined
  return (<>
    <label htmlFor={props.id}>{props.label}</label>
    <input id={props.id} inputMode="decimal" autoComplete="off" value={props.value} onChange={e => props.set(e.target.value)}
      aria-invalid={props.error ? true : undefined} aria-describedby={described} />
    {props.hint && <p id={`${props.id}-h`} className="hint">{props.hint}</p>}
    {props.error && <p id={`${props.id}-e`} role="alert" className="error">{props.error}</p>}
  </>)
}

function Reserve() {
  const [tax, setTax] = useState(''); const [saved, setSaved] = useState(''); const [months, setMonths] = useState('12')
  const eT = amountError(tax, 'The tax bill'), eS = amountError(saved, 'The amount set aside'), eM = monthsError(months, 'The number of months')
  const t = P(tax), s = P(saved), m = N(months)
  const out = !eT && !eS && !eM && t !== null && s !== null && m ? taxReserve(t, s, m) : null
  return (<section className="card"><h2>Tax reserve planner</h2>
    <Field id="tr-t" label="Estimated tax bill (£)" value={tax} set={setTax} error={eT} hint="Use the tax estimate on the Tax estimate page." />
    <Field id="tr-s" label="Already set aside (£)" value={saved} set={setSaved} error={eS} />
    <Field id="tr-m" label="Months until it is due" value={months} set={setMonths} error={eM} />
    {out && <p className="big" aria-live="polite">{pounds(out.monthly)} <small>a month</small></p>}
    {out?.note && <p className="hint">{out.note}</p>}</section>)
}

function Goal() {
  const [target, setTarget] = useState(''); const [saved, setSaved] = useState(''); const [months, setMonths] = useState(''); const [monthly, setMonthly] = useState('')
  const eT = amountError(target, 'The goal amount', true), eS = amountError(saved, 'The amount saved so far'), eM = monthsError(months, 'The number of months'), eMo = amountError(monthly, 'The monthly saving', true)
  const t = P(target), s = P(saved), m = N(months), mo = P(monthly)
  const plan = !eT && !eS && !eM && t !== null && s !== null && m ? savingsPlan(t, s, m) : null
  const reach = !eT && !eS && !eMo && t !== null && s !== null && mo ? monthsToGoal(t, s, mo) : null
  return (<section className="card"><h2>Savings goal</h2>
    <Field id="sg-t" label="Goal amount (£)" value={target} set={setTarget} error={eT} />
    <Field id="sg-s" label="Saved so far (£)" value={saved} set={setSaved} error={eS} />
    <Field id="sg-m" label="I want to reach it in (months)" value={months} set={setMonths} error={eM} />
    {plan && <p className="big" aria-live="polite">{pounds(plan.monthly)} <small>a month</small></p>}
    <Field id="sg-mo" label="Or: I can save per month (£)" value={monthly} set={setMonthly} error={eMo} />
    {reach !== null && <p aria-live="polite">You would reach your goal in about <strong>{reach} month{reach === 1 ? '' : 's'}</strong> (interest not included).</p>}</section>)
}

function Emergency() {
  const [ess, setEss] = useState(''); const [months, setMonths] = useState('3'); const [saved, setSaved] = useState('')
  const eE = amountError(ess, 'Essential spending', true), eM = monthsError(months, 'The months of cover'), eS = amountError(saved, 'The amount saved so far')
  const e = P(ess), s = P(saved), m = N(months)
  const out = !eE && !eM && !eS && e !== null && s !== null && m ? emergencyFund(e, m, s) : null
  return (<section className="card"><h2>Emergency fund</h2>
    <Field id="ef-e" label="Essential spending per month (£)" value={ess} set={setEss} error={eE} hint="Rent or mortgage, bills, food, transport, minimum debt payments." />
    <Field id="ef-m" label="Months of cover" value={months} set={setMonths} error={eM} hint="Three to six months is a common guide; self-employed people often aim higher." />
    <Field id="ef-s" label="Saved so far (£)" value={saved} set={setSaved} error={eS} />
    {out && <p aria-live="polite">Target <strong>{pounds(out.target)}</strong>{out.gap > 0 ? <> · still to save <strong>{pounds(out.gap)}</strong></> : <> · you have reached it</>}</p>}</section>)
}

function Budget() {
  const [pay, setPay] = useState('')
  const ePay = amountError(pay, 'Your monthly take-home money', true)
  const p = P(pay)
  const out = !ePay && p ? budgetSplit(p) : null
  return (<section className="card"><h2>Simple budget (50/30/20)</h2>
    <Field id="bg-p" label="Monthly take-home money after your tax reserve (£)" value={pay} set={setPay} error={ePay} hint="A rule of thumb, not a rule. Adjust it to fit your life." />
    {out && <table aria-live="polite"><tbody>
      <tr><th scope="row">Needs (50%)</th><td>{pounds(out.needs)}</td></tr>
      <tr><th scope="row">Wants (30%)</th><td>{pounds(out.wants)}</td></tr>
      <tr><th scope="row">Savings and debt repayment (20%)</th><td>{pounds(out.savings)}</td></tr></tbody></table>}</section>)
}

export default function Tools() {
  return (<>
    <h1>Money tools</h1>
    <p className="lead">Simple planners for building a tax reserve, saving towards goals and keeping a cushion. Everything is worked out in your browser and nothing you type is stored.</p>
    <Reserve /><Goal /><Emergency /><Budget />
    <aside className="notice">These are planning aids, not financial advice. Interest and changes in your income are not included.</aside>
  </>)
}
