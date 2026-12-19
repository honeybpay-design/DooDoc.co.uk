import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { gbp, parseAmount } from './money'
import { loginUrl, useSession } from './session'

export type Monthly = {
  month: string; previous_month: string; partial: boolean; compared_through_day: number | null; compared_with: string
  income: string; expenses: string; net: string
  previous: { income: string; expenses: string; net: string }
  expense_change_percent: number | null
  categories: { category: string; this_month: string; last_month: string; change: string; change_percent: number | null }[]
  top_expenses: { date: string; description: string; category: string; amount: string }[]
  alerts: { level: 'warn' | 'info'; text: string }[]
  trend: { month: string; income: string; expenses: string; net: string }[]
  note: string
  categories_suggested: { expense: string[]; income: string[] }
}
type Tx = { id: string; occurred_on: string; kind: string; amount: string; category: string | null; description: string | null; provenance: string }
type Preview = { imported: number; duplicates: number; skipped: number; skipped_lines: string[]; income: string; expenses: string; sample: { date: string; description: string; kind: string; category: string | null; amount: string }[] }

export const monthLabel = (m: string) => /^\d{4}-\d{2}$/.test(m)
  ? new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${m}-01T00:00:00Z`)) : m
const dayLabel = (iso: string) => new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }).format(new Date(`${iso}T00:00:00Z`))
const thisMonth = () => new Date().toISOString().slice(0, 7)
const signed = (v: string) => (Number(v) > 0 ? '+' : Number(v) < 0 ? '−' : '') + gbp(Math.abs(Number(v)))
const newKey = () => (globalThis.crypto?.randomUUID?.() ?? `k${Date.now()}${Math.random().toString(16).slice(2)}`)

/** The summary itself. Pure (data in, markup out) so it can be shown with made-up numbers as an example to people on Free. */
export function Summary({ d }: { d: Monthly }) {
  const then = d.partial ? 'same days last month' : 'last month'
  const max = Math.max(1, ...d.categories.flatMap(c => [Number(c.this_month), Number(c.last_month)]))
  return (
    <>
      <p className="hint">
        {d.partial ? `So far this month, up to day ${d.compared_through_day}, compared with the ${then}.` : `The whole of ${monthLabel(d.month)}, compared with ${monthLabel(d.previous_month)}.`}
      </p>
      <section aria-label="This month at a glance" className="ws-tiles">
        <div className="ws-tile"><span className="ws-k">Money in</span><strong className="ws-v">{gbp(d.income)}</strong><span className="hint">{gbp(d.previous.income)} {then}</span></div>
        <div className="ws-tile"><span className="ws-k">Money out</span><strong className="ws-v">{gbp(d.expenses)}</strong>
          <span className="hint">{gbp(d.previous.expenses)} {then}{d.expense_change_percent !== null && ` (${d.expense_change_percent > 0 ? '+' : ''}${d.expense_change_percent}%)`}</span></div>
        <div className="ws-tile"><span className="ws-k">Left over</span><strong className="ws-v">{signed(d.net)}</strong><span className="hint">{signed(d.previous.net)} {then}</span></div>
      </section>

      <div role="status" aria-live="polite" className="mny-alerts">
        {d.alerts.map(a => <p key={a.text} className={a.level === 'warn' ? 'mny-alert mny-warn' : 'mny-alert'}><strong>{a.level === 'warn' ? 'Worth a look: ' : 'Note: '}</strong>{a.text}</p>)}
      </div>

      <h2 className="ws-h">Where the money went</h2>
      {d.categories.length === 0 ? <p>No spending recorded for this month yet.</p> : (
        <table className="mny-table">
          <caption className="sr-only">Spending by category, this month and {then}</caption>
          <thead><tr><th scope="col">Category</th><th scope="col">This month</th><th scope="col">{d.partial ? 'Same days last month' : 'Last month'}</th><th scope="col">Change</th></tr></thead>
          <tbody>
            {d.categories.map(c => (
              <tr key={c.category}>
                <th scope="row">{c.category}
                  <span className="mny-bars" aria-hidden="true"><i style={{ width: `${(Number(c.this_month) / max) * 100}%` }} /><i className="mny-then" style={{ width: `${(Number(c.last_month) / max) * 100}%` }} /></span>
                </th>
                <td>{gbp(c.this_month)}</td><td>{gbp(c.last_month)}</td>
                <td className={Number(c.change) > 0 ? 'mny-up' : undefined}>{signed(c.change)}{c.change_percent !== null && ` (${c.change_percent > 0 ? '+' : ''}${c.change_percent}%)`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {d.top_expenses.length > 0 && (<>
        <h2 className="ws-h">Biggest payments this month</h2>
        <ul className="mny-list">{d.top_expenses.map((t, i) => <li key={i}><span>{dayLabel(t.date)}</span><span>{t.description || t.category}</span><strong>{gbp(t.amount)}</strong></li>)}</ul>
      </>)}

      <h2 className="ws-h">The last six months</h2>
      <table className="mny-table">
        <thead><tr><th scope="col">Month</th><th scope="col">In</th><th scope="col">Out</th><th scope="col">Left over</th></tr></thead>
        <tbody>{d.trend.map(t => <tr key={t.month}><th scope="row">{monthLabel(t.month)}</th><td>{gbp(t.income)}</td><td>{gbp(t.expenses)}</td><td>{signed(t.net)}</td></tr>)}</tbody>
      </table>
    </>
  )
}

const SAMPLE: Monthly = {
  month: '2026-07', previous_month: '2026-06', partial: false, compared_through_day: null, compared_with: 'last month',
  income: '2400.00', expenses: '1180.00', net: '1220.00', previous: { income: '2650.00', expenses: '760.00', net: '1890.00' }, expense_change_percent: 55,
  categories: [
    { category: 'Travel', this_month: '420.00', last_month: '95.00', change: '325.00', change_percent: 342 },
    { category: 'Software & subscriptions', this_month: '310.00', last_month: '295.00', change: '15.00', change_percent: 5 },
    { category: 'Food & drink', this_month: '260.00', last_month: '240.00', change: '20.00', change_percent: 8 },
    { category: 'Phone & internet', this_month: '190.00', last_month: '130.00', change: '60.00', change_percent: 46 }],
  top_expenses: [{ date: '2026-07-04', description: 'Train tickets', category: 'Travel', amount: '210.00' }],
  alerts: [{ level: 'warn', text: 'You have spent £420.00 more than last month (£1,180.00 compared with £760.00). Most of the rise: Travel (+£325.00), Phone & internet (+£60.00).' }],
  trend: [{ month: '2026-05', income: '2500.00', expenses: '700.00', net: '1800.00' }, { month: '2026-06', income: '2650.00', expenses: '760.00', net: '1890.00' }, { month: '2026-07', income: '2400.00', expenses: '1180.00', net: '1220.00' }],
  note: '', categories_suggested: { expense: [], income: [] },
}

export function Locked({ signedIn }: { signedIn: boolean }) {
  return (
    <>
      <section className="notice mny-lock">
        <h2>Your monthly summary is part of Plus and Pro</h2>
        <p>See what came in and went out each month, how this month compares with last, and what the difference is made of, so a bigger bill never comes as a surprise.</p>
        {signedIn ? <a className="btn btn-outline" href="#/pricing">See membership options</a> : <a className="btn btn-outline" href={loginUrl('/money')}>Sign in</a>}
      </section>
      <h2 className="ws-h">Example (made-up numbers)</h2>
      <div className="mny-example" aria-label="Example summary with made-up numbers"><Summary d={SAMPLE} /></div>
    </>
  )
}

export default function Money() {
  const { session } = useSession()
  const [month, setMonth] = useState(thisMonth)
  const [data, setData] = useState<Monthly | null>(null)
  const [txs, setTxs] = useState<Tx[]>([])
  const [problem, setProblem] = useState('')
  const [lockedOut, setLockedOut] = useState(false)

  const reload = useCallback(async () => {
    const [m, t] = await Promise.all([fetch(`/v1/financial/monthly?month=${month}`), fetch(`/v1/transactions?month=${month}`)]).catch(() => [null, null] as const)
    if (!m || !t) { setProblem('We could not load your summary. Please try again in a moment.'); return }
    if (m.status === 402) { setLockedOut(true); return }
    if (!m.ok) { setProblem('We could not load your summary.'); return }
    setLockedOut(false); setProblem('')
    setData(await m.json()); setTxs(t.ok ? await t.json() : [])
  }, [month])
  useEffect(() => { if (session?.signed_in) reload() }, [session?.signed_in, reload])

  if (session && !session.signed_in) return <><h1>Your money, month by month</h1><Locked signedIn={false} /></>
  if (session && session.tier === 'free') return <><h1>Your money, month by month</h1><Locked signedIn /></>

  const shift = (n: number) => {
    const [y, m] = month.split('-').map(Number)
    const d = new Date(Date.UTC(y, m - 1 + n, 1))
    const next = d.toISOString().slice(0, 7)
    if (next <= thisMonth()) setMonth(next)
  }

  return (
    <>
      <h1>Your money, month by month</h1>
      <p className="lead">Add what comes in and goes out, or import a bank statement. We show how this month compares with last month and what changed. Your entries are stored in your account so they are here next time.</p>

      <div className="mny-month" role="group" aria-label="Choose a month">
        <button type="button" onClick={() => shift(-1)} aria-label="Previous month">←</button>
        <strong aria-live="polite">{monthLabel(month)}</strong>
        <button type="button" onClick={() => shift(1)} disabled={month >= thisMonth()} aria-label="Next month">→</button>
      </div>

      {problem && <p role="alert" className="error">{problem}</p>}
      {lockedOut && <Locked signedIn />}
      {!data && !problem && !lockedOut && <p className="hint">Loading…</p>}
      {data && <Summary d={data} />}

      {data && <AddForm suggestions={data.categories_suggested} onDone={reload} />}
      {data && <ImportBox onDone={reload} />}
      {data && <Entries txs={txs} suggestions={data.categories_suggested.expense} onDone={reload} />}

      <aside className="notice">
        <strong>Based only on what you add or import.</strong> We do not see your bank. Transfers between your own accounts should be marked
        “not income or spending” so they are left out. This is a record-keeping aid, not tax or financial advice.
      </aside>
    </>
  )
}

async function send(url: string, body: unknown, key?: string): Promise<{ ok: boolean; status: number; json: any }> {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', ...(key ? { 'Idempotency-Key': key } : {}) }, body: JSON.stringify(body) })
  return { ok: res.ok, status: res.status, json: await res.json().catch(() => ({})) }
}
const why = (r: { status: number; json: any }) => r.status === 402 ? 'This is part of Plus and Pro.' : typeof r.json?.detail === 'string' ? r.json.detail : 'Something went wrong. Please try again.'

function AddForm({ suggestions, onDone }: { suggestions: Monthly['categories_suggested']; onDone: () => void }) {
  const [kind, setKind] = useState<'income' | 'expense'>('expense')
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [amount, setAmount] = useState('')
  const [category, setCategory] = useState('')
  const [text, setText] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const a = parseAmount(amount)
    if (!a || Number(a) <= 0) { setMsg('Enter an amount above £0, for example 42.50.'); return }
    setBusy(true)
    const r = await send('/v1/transactions', { occurred_on: date, kind, amount: a, category: category.trim() || null, description: text.trim() || null }, newKey())
    setBusy(false)
    if (!r.ok) { setMsg(why(r)); return }
    setAmount(''); setText(''); setMsg('Added.'); onDone()
  }
  const list = kind === 'income' ? suggestions.income : suggestions.expense
  return (
    <section aria-labelledby="mny-add">
      <h2 className="ws-h" id="mny-add">Add an entry</h2>
      <form onSubmit={submit} noValidate>
        <div className="inv-row">
          <div><label htmlFor="mny-kind">Type</label><select id="mny-kind" value={kind} onChange={e => setKind(e.target.value as 'income' | 'expense')}><option value="expense">Money out</option><option value="income">Money in</option></select></div>
          <div><label htmlFor="mny-date">Date</label><input id="mny-date" type="date" value={date} max={new Date().toISOString().slice(0, 10)} onChange={e => setDate(e.target.value)} /></div>
        </div>
        <div className="inv-row">
          <div><label htmlFor="mny-amt">Amount (£)</label><input id="mny-amt" inputMode="decimal" autoComplete="off" value={amount} onChange={e => setAmount(e.target.value)} /></div>
          <div><label htmlFor="mny-cat">Category</label><input id="mny-cat" list="mny-cats" autoComplete="off" value={category} onChange={e => setCategory(e.target.value)} /><datalist id="mny-cats">{list.map(c => <option key={c} value={c} />)}</datalist></div>
        </div>
        <label htmlFor="mny-desc">What was it? (optional)</label>
        <input id="mny-desc" autoComplete="off" maxLength={500} value={text} onChange={e => setText(e.target.value)} />
        <button type="submit" disabled={busy}>Add</button>
        <p role="status" className="hint">{msg}</p>
      </form>
    </section>
  )
}

function ImportBox({ onDone }: { onDone: () => void }) {
  const [csv, setCsv] = useState('')
  const [preview, setPreview] = useState<Preview | null>(null)
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const pick = async (file: File | undefined) => {
    setPreview(null); setMsg('')
    if (!file) return
    if (file.size > 900_000) { setMsg('That file is too large. Export a shorter period from your bank.'); return }
    const text = await file.text()
    setCsv(text); setBusy(true)
    const r = await send('/v1/transactions/import', { csv: text, dry_run: true })
    setBusy(false)
    if (!r.ok) { setMsg(why(r)); return }
    setPreview(r.json)
  }
  const confirm = async () => {
    setBusy(true)
    const r = await send('/v1/transactions/import', { csv })
    setBusy(false)
    if (!r.ok) { setMsg(why(r)); return }
    setMsg(`Imported ${r.json.imported} entries.`); setPreview(null); setCsv(''); onDone()
  }
  return (
    <section aria-labelledby="mny-imp">
      <h2 className="ws-h" id="mny-imp">Import a bank statement</h2>
      <p className="hint">Download a CSV from your online banking and choose it here. It needs a Date column and either one Amount column (money out as a minus) or Money in and Money out columns. Nothing is stored until you confirm, and importing the same statement again adds nothing twice. We suggest a category for each line; you can change them below.</p>
      <label htmlFor="mny-file">Statement file (.csv)</label>
      <input id="mny-file" type="file" accept=".csv,text/csv" onChange={e => pick(e.target.files?.[0])} />
      {preview && (
        <div className="notice" role="status">
          <p><strong>{preview.imported} new entries</strong> ({gbp(preview.income)} in, {gbp(preview.expenses)} out)
            {preview.duplicates > 0 && `, ${preview.duplicates} already imported`}{preview.skipped > 0 && `, ${preview.skipped} lines we could not read`}.</p>
          {preview.sample.length > 0 && <ul className="mny-list">{preview.sample.map((s, i) => <li key={i}><span>{dayLabel(s.date)}</span><span>{s.description || '(no description)'}</span><strong>{s.kind === 'income' ? '+' : '−'}{gbp(s.amount)}</strong></li>)}</ul>}
          {preview.skipped_lines.length > 0 && <details><summary>Lines we skipped</summary><ul>{preview.skipped_lines.map(l => <li key={l}>{l}</li>)}</ul></details>}
          <button type="button" onClick={confirm} disabled={busy || preview.imported === 0}>Import {preview.imported} entries</button>
        </div>
      )}
      <p role="status" className="hint">{msg}</p>
    </section>
  )
}

const TRANSFER = '__transfer', AS_IN = '__in', AS_OUT = '__out'

function Entries({ txs, suggestions, onDone }: { txs: Tx[]; suggestions: string[]; onDone: () => void }) {
  const [msg, setMsg] = useState('')
  const change = async (t: Tx, value: string) => {
    const kind = value === TRANSFER ? 'transfer' : value === AS_IN ? 'income' : value === AS_OUT ? 'expense' : t.kind
    const category = [TRANSFER, AS_IN, AS_OUT].includes(value) ? t.category : value || null
    const r = await send('/v1/transactions', { occurred_on: t.occurred_on, kind, amount: t.amount, description: t.description, category, corrects_id: t.id }, newKey())
    setMsg(r.ok ? 'Updated.' : why(r)); if (r.ok) onDone()
  }
  const shown = txs.slice().reverse().slice(0, 100)
  return (
    <section aria-labelledby="mny-ent">
      <h2 className="ws-h" id="mny-ent">Entries this month</h2>
      {shown.length === 0 ? <p>Nothing here yet.</p> : (
        <ul className="mny-entries">
          {shown.map(t => {
            const isTransfer = t.kind === 'transfer'
            const options = Array.from(new Set([...(t.kind === 'income' ? ['Sales', 'Other income'] : suggestions), ...(t.category ? [t.category] : [])]))
            return (
              <li key={t.id}>
                <span>{dayLabel(t.occurred_on)}</span>
                <span>{t.description || '(no description)'}{t.provenance === 'bank_import' && <span className="badge"> imported</span>}</span>
                <strong className={t.kind === 'income' ? 'mny-in' : undefined}>{isTransfer ? '' : t.kind === 'income' ? '+' : '−'}{gbp(t.amount)}</strong>
                <select aria-label={`Category for ${t.description || 'this entry'}, ${gbp(t.amount)}`} value={isTransfer ? TRANSFER : t.category ?? ''} onChange={e => change(t, e.target.value)}>
                  {isTransfer ? (<>
                    <option value={TRANSFER}>Transfer (left out of the totals)</option>
                    <option value={AS_IN}>Count as money in</option>
                    <option value={AS_OUT}>Count as money out</option>
                  </>) : (<>
                    <option value="">Uncategorised</option>
                    {options.map(c => <option key={c} value={c}>{c}</option>)}
                    <option value={TRANSFER}>Not income or spending (transfer)</option>
                  </>)}
                </select>
              </li>
            )
          })}
        </ul>
      )}
      <p role="status" className="hint">{msg}</p>
    </section>
  )
}
