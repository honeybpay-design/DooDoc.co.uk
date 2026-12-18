import { useState } from 'react'
import { gbp, parseAmount } from './money'
import { budgetSplit, emergencyFund, monthsToGoal, savingsPlan, taxReserve, toPence } from './planners'

const P = (v: string) => { const a = parseAmount(v || '0'); return a === null ? null : toPence(a) }
const pounds = (p: number) => gbp(p / 100)
const N = (v: string) => (/^\d{1,3}$/.test(v) ? Number(v) : null)

function Field(props: { id: string; label: string; value: string; set: (v: string) => void; hint?: string }) {
  return (<>
    <label htmlFor={props.id}>{props.label}</label>
    <input id={props.id} inputMode="decimal" autoComplete="off" value={props.value} onChange={e => props.set(e.target.value)} />
    {props.hint && <p className="hint">{props.hint}</p>}
  </>)
}

function Reserve() {
  const [tax, setTax] = useState(''); const [saved, setSaved] = useState(''); const [months, setMonths] = useState('12')
  const t = P(tax), s = P(saved), m = N(months)
  const out = t !== null && s !== null && m ? taxReserve(t, s, m) : null
  return (<section className="card"><h2>Tax reserve planner</h2>
    <Field id="tr-t" label="Estimated tax bill (£)" value={tax} set={setTax} hint="Use the tax estimate on the Tax estimate page." />
    <Field id="tr-s" label="Already set aside (£)" value={saved} set={setSaved} />
    <Field id="tr-m" label="Months until it is due" value={months} set={setMonths} />
    {out && <p className="big" aria-live="polite">{pounds(out.monthly)} <small>a month</small></p>}
    {out?.note && <p className="hint">{out.note}</p>}</section>)
}

function Goal() {
  const [target, setTarget] = useState(''); const [saved, setSaved] = useState(''); const [months, setMonths] = useState(''); const [monthly, setMonthly] = useState('')
  const t = P(target), s = P(saved), m = N(months), mo = P(monthly)
  const plan = t !== null && s !== null && m ? savingsPlan(t, s, m) : null
  const reach = t !== null && s !== null && mo ? monthsToGoal(t, s, mo) : null
  return (<section className="card"><h2>Savings goal</h2>
    <Field id="sg-t" label="Goal amount (£)" value={target} set={setTarget} />
    <Field id="sg-s" label="Saved so far (£)" value={saved} set={setSaved} />
    <Field id="sg-m" label="I want to reach it in (months)" value={months} set={setMonths} />
    {plan && <p className="big" aria-live="polite">{pounds(plan.monthly)} <small>a month</small></p>}
    <Field id="sg-mo" label="Or: I can save per month (£)" value={monthly} set={setMonthly} />
    {reach !== null && <p aria-live="polite">You would reach your goal in about <strong>{reach} month{reach === 1 ? '' : 's'}</strong> (interest not included).</p>}</section>)
}

function Emergency() {
  const [ess, setEss] = useState(''); const [months, setMonths] = useState('3'); const [saved, setSaved] = useState('')
  const e = P(ess), s = P(saved), m = N(months)
  const out = e !== null && s !== null && m ? emergencyFund(e, m, s) : null
  return (<section className="card"><h2>Emergency fund</h2>
    <Field id="ef-e" label="Essential spending per month (£)" value={ess} set={setEss} hint="Rent or mortgage, bills, food, transport, minimum debt payments." />
    <Field id="ef-m" label="Months of cover" value={months} set={setMonths} hint="Three to six months is a common guide; self-employed people often aim higher." />
    <Field id="ef-s" label="Saved so far (£)" value={saved} set={setSaved} />
    {out && <p aria-live="polite">Target <strong>{pounds(out.target)}</strong>{out.gap > 0 ? <> · still to save <strong>{pounds(out.gap)}</strong></> : <> · you have reached it</>}</p>}</section>)
}

function Budget() {
  const [pay, setPay] = useState('')
  const p = P(pay)
  const out = p ? budgetSplit(p) : null
  return (<section className="card"><h2>Simple budget (50/30/20)</h2>
    <Field id="bg-p" label="Monthly take-home money after your tax reserve (£)" value={pay} set={setPay} hint="A rule of thumb, not a rule. Adjust it to fit your life." />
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
