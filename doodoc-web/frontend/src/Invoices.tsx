import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { loginUrl, useSession } from './session'
import { setUnsavedGuard } from './unsaved'
import { gbp } from './money'
import {
  UNIT_LABEL, VAT_OPTIONS, addDays, buildUbl, emptyLine, emptyParty, fileSafe, fmt, isoDate, needsBuyerVat, penceOf, parseQty, totals, validate,
  xmlDownloadedMessage, type Invoice, type Line, type Party, type VatCode,
} from './einvoice'

const pounds = (p: number) => gbp(p / 100)

function Text(props: { id: string; label: string; value: string; set: (v: string) => void; type?: string; hint?: string; auto?: string }) {
  return (<>
    <label htmlFor={props.id}>{props.label}</label>
    <input id={props.id} type={props.type ?? 'text'} autoComplete={props.auto ?? 'off'} value={props.value} onChange={e => props.set(e.target.value)} />
    {props.hint && <p className="hint">{props.hint}</p>}
  </>)
}

function PartyFields({ id, title, p, set, vat, vatLabel }: { id: string; title: string; p: Party; set: (p: Party) => void; vat?: boolean; vatLabel?: string }) {
  const u = (k: keyof Party) => (v: string) => set({ ...p, [k]: v })
  return (
    <fieldset className="inv-fs"><legend>{title}</legend>
      <Text id={`${id}-n`} label="Name or business name" value={p.name} set={u('name')} />
      <Text id={`${id}-e`} label="Email" type="email" value={p.email} set={u('email')} hint="Used as the e-invoice address." />
      <Text id={`${id}-s`} label="Street" value={p.street} set={u('street')} />
      <div className="inv-row">
        <div><Text id={`${id}-c`} label="Town or city" value={p.city} set={u('city')} /></div>
        <div><Text id={`${id}-p`} label="Postcode" value={p.postcode} set={u('postcode')} /></div>
      </div>
      {vat && <Text id={`${id}-v`} label={vatLabel ?? 'VAT number (only if VAT registered)'} value={p.vatId} set={u('vatId')} />}
      <Text id={`${id}-r`} label="Company number (optional)" value={p.companyNo} set={u('companyNo')} />
    </fieldset>
  )
}

function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const a = document.createElement('a')
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const longDate = (iso: string) => /^\d{4}-\d{2}-\d{2}$/.test(iso)
  ? new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(iso + 'T00:00:00Z')) : ''

type Status = 'draft' | 'sent' | 'paid'
type Saved = { id: string; number: string; client_name: string; status: Status; total: string; updated_at: string }
type SavedList = { tier: string; limit: number | null; can_save: boolean; invoices: Saved[] }

const blank = (): Invoice => {
  const today = isoDate(new Date())
  return { number: '', issueDate: today, dueDate: addDays(today, 30), buyerRef: '', note: '', vatRegistered: false,
    seller: emptyParty(), buyer: emptyParty(), lines: [emptyLine()], accountName: '', sortCode: '', accountNumber: '' }
}

export default function Invoices({ id }: { id?: string }) {
  const { session } = useSession()
  const [inv, setInv] = useState<Invoice>(blank)
  const [status, setStatus] = useState<Status>('draft')
  const [savedId, setSavedId] = useState<string | null>(null)
  const [list, setList] = useState<SavedList | null>(null)
  const [dirty, setDirty] = useState(false)
  const [saveMsg, setSaveMsg] = useState('')
  const [saving, setSaving] = useState(false)

  const refresh = useCallback(() => fetch('/v1/invoices').then(r => r.ok ? r.json() : null).then(setList).catch(() => setList(null)), [])
  useEffect(() => { if (session?.signed_in) refresh() }, [session?.signed_in, refresh])

  // Unsaved changes: warn on reload or close (browser) and on leaving through a link (router, see unsaved.ts).
  const dirtyRef = useRef(false)
  dirtyRef.current = dirty
  useEffect(() => {
    setUnsavedGuard(() => dirtyRef.current)
    const warn = (e: BeforeUnloadEvent) => { if (dirtyRef.current) { e.preventDefault(); e.returnValue = '' } }
    window.addEventListener('beforeunload', warn)
    return () => { window.removeEventListener('beforeunload', warn); setUnsavedGuard(null) }
  }, [])

  const load = useCallback(async (invoiceId: string) => {
    const res = await fetch(`/v1/invoices/${invoiceId}`)
    if (!res.ok) { setSaveMsg(res.status === 404 ? 'We could not find that saved invoice.' : 'Could not open that invoice.'); return }
    const d = await res.json()
    setInv({ ...blank(), ...d.data }); setStatus(d.status); setSavedId(d.id); setDirty(false); setSaveMsg('')
  }, [])
  useEffect(() => { if (id && session?.signed_in && id !== savedId) load(id) }, [id, session?.signed_in])   // eslint-disable-line react-hooks/exhaustive-deps
  const [errors, setErrors] = useState<string[]>([])
  const [done, setDone] = useState('')
  const t = useMemo(() => totals(inv), [inv])
  const up = (patch: Partial<Invoice>) => { setInv(v => ({ ...v, ...patch })); setDirty(true); setSaveMsg('') }
  const setLine = (i: number, patch: Partial<Line>) => up({ lines: inv.lines.map((l, j) => (j === i ? { ...l, ...patch } : l)) })

  async function save() {
    setSaveMsg('')
    if (!inv.number.trim()) { setSaveMsg('Give the invoice a number before saving it.'); return }
    setSaving(true)
    try {
      const body = { number: inv.number.trim(), client_name: inv.buyer.name.trim(), status, total: (t.gross / 100).toFixed(2), data: { ...inv, status } }
      const res = await fetch(savedId ? `/v1/invoices/${savedId}` : '/v1/invoices', { method: savedId ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      if (res.status === 402) { const d = await res.json().catch(() => null); setSaveMsg(d?.detail?.limit != null ? d.detail.message : 'Saving invoices is part of Plus and Pro.'); return }
      if (res.status === 401) { setSaveMsg('Please sign in to save invoices.'); return }
      if (!res.ok) { setSaveMsg('Sorry, we could not save that. Your changes are still here. Please try again.'); return }
      const d = await res.json()
      setSavedId(d.id); setDirty(false); setSaveMsg('Saved.')
      window.history.replaceState(null, '', `#/invoices/${d.id}`)   // reload-safe address; no navigation, so no remount
      refresh()
    } catch { setSaveMsg('Sorry, we could not save that. Your changes are still here. Please try again.') } finally { setSaving(false) }
  }
  function newInvoice() {
    if (dirty && !window.confirm('You have unsaved changes. Start a new invoice and discard them?')) return
    setInv(blank()); setStatus('draft'); setSavedId(null); setDirty(false); setSaveMsg('')
    window.history.replaceState(null, '', '#/invoices')
  }
  function open(invoiceId: string) {
    if (dirty && !window.confirm('You have unsaved changes. Open another invoice and discard them?')) return
    window.history.replaceState(null, '', `#/invoices/${invoiceId}`)
    load(invoiceId)
  }
  async function remove(s: Saved) {
    if (!window.confirm(`Delete invoice ${s.number}? This cannot be undone.`)) return
    const res = await fetch(`/v1/invoices/${s.id}`, { method: 'DELETE' })
    if (!res.ok) { setSaveMsg('Could not delete that invoice.'); return }
    if (s.id === savedId) { setInv(blank()); setStatus('draft'); setSavedId(null); setDirty(false); window.history.replaceState(null, '', '#/invoices') }
    setSaveMsg('Deleted.'); refresh()
  }
  async function mark(s: Saved, next: Status) {
    const res = await fetch(`/v1/invoices/${s.id}/status`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status: next }) })
    if (!res.ok) { setSaveMsg('Could not change the status.'); return }
    if (s.id === savedId) setStatus(next)
    refresh()
  }


  function SavedPanel() {
    if (!session) return null
    if (!session.signed_in) return <section className="card" aria-labelledby="sv-h"><h2 id="sv-h">Saved invoices</h2><p>Members can save, edit and reopen their invoices. <a href={loginUrl('/invoices')}>Sign in</a> or <a href="#/pricing">see membership</a>.</p></section>
    if (list && !list.can_save && list.invoices.length === 0) return <section className="card" aria-labelledby="sv-h"><h2 id="sv-h">Saved invoices</h2><p>Saving invoices is part of Plus and Pro. <a href="#/pricing">See membership options</a>. You can still build, print and download invoices for free.</p></section>
    return (
      <section className="card" aria-labelledby="sv-h"><h2 id="sv-h">Saved invoices{list && list.limit !== null && list.can_save ? ` (${list.invoices.length} of ${list.limit})` : ''}</h2>
        {list && !list.can_save && <p className="error">Your plan has ended, so you can view and delete saved invoices but not add or change them. <a href="#/pricing">Renew</a></p>}
        {list && list.invoices.length === 0 && <p>Nothing saved yet. Fill in an invoice below and choose Save.</p>}
        <ul className="saved-list">
          {list?.invoices.map(s => (
            <li key={s.id}>
              <span><strong>{s.number}</strong> {s.client_name && <>· {s.client_name}</>} · £{s.total} <span className={`badge ${s.status}`}>{s.status}</span></span>
              <span className="acct-actions">
                <button type="button" onClick={() => open(s.id)}>Open</button>
                {list.can_save && <>
                  <label className="sr-only" htmlFor={`st-${s.id}`}>Status of {s.number}</label>
                  <select id={`st-${s.id}`} value={s.status} onChange={e => mark(s, e.target.value as Status)}>
                    <option value="draft">Draft</option><option value="sent">Sent</option><option value="paid">Paid</option>
                  </select></>}
                <button type="button" className="link" onClick={() => remove(s)}>Delete</button>
              </span>
            </li>
          ))}
        </ul>
      </section>
    )
  }

  function run(kind: 'xml' | 'print') {
    const e = validate(inv)
    setErrors(e); setDone('')
    if (e.length) { document.getElementById('inv-errors')?.focus(); return }
    if (kind === 'xml') {
      const name = `${fileSafe(inv.number)}.xml`
      download(name, buildUbl(inv), 'application/xml')
      setDone(xmlDownloadedMessage(name))
    } else window.print()
  }

  return (
    <>
      <h1>Invoices</h1>
      <p className="lead">Create a professional invoice, print it or save it as a PDF, and download it as an e-invoice file (Peppol BIS Billing 3.0, UBL XML) for customers who ask for one. It is worked out in your browser. Nothing is stored unless you are a Plus or Pro member and choose to save the invoice.</p>

      {SavedPanel()}

      <div className="inv-layout">
        <div className="inv-form">
          <fieldset className="inv-fs"><legend>Invoice details</legend>
            <Text id="i-n" label="Invoice number" value={inv.number} set={v => up({ number: v })} hint="For example INV-0001." />
            <div className="inv-row">
              <div><Text id="i-d" label="Issue date" type="date" value={inv.issueDate} set={v => up({ issueDate: v })} /></div>
              <div><Text id="i-du" label="Due date" type="date" value={inv.dueDate} set={v => up({ dueDate: v })} /></div>
            </div>
            <Text id="i-r" label="Customer reference" value={inv.buyerRef} set={v => up({ buyerRef: v })} hint="Their purchase order number or the name of the person who asked for the work. E-invoices require one." />
            <label htmlFor="i-vat">VAT</label>
            <select id="i-vat" value={inv.vatRegistered ? 'yes' : 'no'} onChange={e => up({ vatRegistered: e.target.value === 'yes' })}>
              <option value="no">Not VAT registered (no VAT added)</option>
              <option value="yes">VAT registered: choose the VAT rate on each line</option>
            </select>
          </fieldset>

          <PartyFields id="s" title="From (you)" p={inv.seller} set={p => up({ seller: p })} vat={inv.vatRegistered} />
          <PartyFields id="b" title="To (your customer)" p={inv.buyer} set={p => up({ buyer: p })} vat={needsBuyerVat(inv)} vatLabel="Customer VAT number (needed for reverse charge)" />

          <fieldset className="inv-fs"><legend>Lines</legend>
            {inv.lines.map((l, i) => (
              <div className="inv-line" key={i}>
                <Text id={`l-d${i}`} label={`Line ${i + 1} description`} value={l.description} set={v => setLine(i, { description: v })} />
                <div className="inv-row3">
                  <div><Text id={`l-q${i}`} label="Quantity" value={l.qty} set={v => setLine(i, { qty: v })} /></div>
                  <div>
                    <label htmlFor={`l-u${i}`}>Unit</label>
                    <select id={`l-u${i}`} value={l.unitCode} onChange={e => setLine(i, { unitCode: e.target.value as Line['unitCode'] })}>
                      {(Object.keys(UNIT_LABEL) as Line['unitCode'][]).map(k => <option key={k} value={k}>{UNIT_LABEL[k]}</option>)}
                    </select>
                  </div>
                  <div><Text id={`l-p${i}`} label="Price each (£)" value={l.unitPrice} set={v => setLine(i, { unitPrice: v })} /></div>
                </div>
                {inv.vatRegistered && (<>
                  <label htmlFor={`l-v${i}`}>VAT on this line</label>
                  <select id={`l-v${i}`} value={l.vat} onChange={e => setLine(i, { vat: e.target.value as VatCode })}>
                    {(Object.keys(VAT_OPTIONS) as VatCode[]).map(k => <option key={k} value={k}>{VAT_OPTIONS[k].label}</option>)}
                  </select>
                </>)}
                {inv.lines.length > 1 && <button type="button" className="link" onClick={() => up({ lines: inv.lines.filter((_, j) => j !== i) })}>Remove line {i + 1}</button>}
              </div>
            ))}
            <button type="button" onClick={() => up({ lines: [...inv.lines, emptyLine()] })}>Add a line</button>
          </fieldset>

          <fieldset className="inv-fs"><legend>Payment (optional)</legend>
            <Text id="p-n" label="Account name" value={inv.accountName} set={v => up({ accountName: v })} />
            <div className="inv-row">
              <div><Text id="p-s" label="Sort code" value={inv.sortCode} set={v => up({ sortCode: v })} hint="6 digits, for example 12-34-56" /></div>
              <div><Text id="p-a" label="Account number" value={inv.accountNumber} set={v => up({ accountNumber: v })} hint="8 digits" /></div>
            </div>
            <Text id="p-note" label="Note to your customer (optional)" value={inv.note} set={v => up({ note: v })} />
          </fieldset>
        </div>

        <div className="inv-side">
          <section className="inv-sheet" aria-label="Invoice preview">
            <header className="inv-top">
              <h2>Invoice</h2>
              <dl>
                <div><dt>Number</dt><dd>{inv.number || '—'}</dd></div>
                <div><dt>Issued</dt><dd>{longDate(inv.issueDate) || '—'}</dd></div>
                <div><dt>Due</dt><dd>{longDate(inv.dueDate) || '—'}</dd></div>
                {inv.buyerRef && <div><dt>Your ref</dt><dd>{inv.buyerRef}</dd></div>}
              </dl>
            </header>
            <div className="inv-parties">
              {([['From', inv.seller], ['To', inv.buyer]] as const).map(([h, p]) => (
                <address key={h}><strong>{h}</strong><br />
                  {p.name || '—'}<br />{p.street}{p.street && <br />}{[p.city, p.postcode].filter(Boolean).join(' ')}{(p.city || p.postcode) && <br />}
                  {p.email}
                  {h === 'From' && inv.vatRegistered && inv.seller.vatId && <><br />VAT no. {inv.seller.vatId}</>}
                  {h === 'To' && needsBuyerVat(inv) && p.vatId && <><br />VAT no. {p.vatId}</>}
                  {p.companyNo && <><br />Company no. {p.companyNo}</>}
                </address>
              ))}
            </div>
            <table>
              <thead><tr><th scope="col">Description</th><th scope="col">Qty</th><th scope="col">Price</th><th scope="col">Amount</th></tr></thead>
              <tbody>
                {inv.lines.map((l, i) => (
                  <tr key={i}>
                    <th scope="row">{l.description || '—'}</th>
                    <td>{parseQty(l.qty) ?? '—'} {parseQty(l.qty) !== null ? UNIT_LABEL[l.unitCode].toLowerCase() + (Number(l.qty) === 1 ? '' : 's') : ''}</td>
                    <td>{penceOf(l.unitPrice) !== null ? pounds(penceOf(l.unitPrice)!) : '—'}</td>
                    <td>{pounds(t.lines[i])}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr><th scope="row" colSpan={3}>Subtotal</th><td>{pounds(t.net)}</td></tr>
                {inv.vatRegistered && t.groups.map(g => (
                  <tr key={g.key}>
                    <th scope="row" colSpan={3}>{g.cat === 'S' ? `VAT at ${g.rate}%` : g.cat === 'Z' ? 'VAT at 0% (zero rated)' : g.cat === 'E' ? 'Exempt from VAT' : 'Reverse charge: customer accounts for VAT'}</th>
                    <td>{pounds(g.vat)}</td>
                  </tr>
                ))}
                <tr className="total"><th scope="row" colSpan={3}>Total due</th><td>{pounds(t.gross)}</td></tr>
              </tfoot>
            </table>
            {!inv.vatRegistered && <p className="hint">Not VAT registered: no VAT charged.</p>}
            {inv.sortCode && inv.accountNumber && (
              <p><strong>Pay by bank transfer</strong><br />{inv.accountName && <>{inv.accountName}<br /></>}Sort code {inv.sortCode} · Account {inv.accountNumber}<br />Use reference {inv.number || 'the invoice number'}</p>
            )}
            {inv.note && <p>{inv.note}</p>}
          </section>

          {session?.signed_in && list?.can_save !== false && (
            <div className="inv-actions">
              <label htmlFor="i-status" className="sr-only">Invoice status</label>
              <select id="i-status" value={status} onChange={e => { setStatus(e.target.value as Status); setDirty(true); setSaveMsg('') }}>
                <option value="draft">Draft</option><option value="sent">Sent</option><option value="paid">Paid</option>
              </select>
              <button type="button" disabled={saving} onClick={save}>{saving ? 'Saving…' : savedId ? 'Save changes' : 'Save invoice'}</button>
              <button type="button" className="link" onClick={newInvoice}>New invoice</button>
            </div>
          )}
          <div aria-live="polite">
            {dirty && <p className="unsaved">You have unsaved changes.</p>}
            {saveMsg && <p role="status">{saveMsg}</p>}
          </div>
          <div className="inv-actions">
            <button type="button" onClick={() => run('print')}>Print or save as PDF</button>
            <button type="button" onClick={() => run('xml')}>Download e-invoice (XML)</button>
          </div>
          <div role="status" className="inv-done">{done && <p>{done}</p>}</div>
          <div id="inv-errors" tabIndex={-1} aria-live="polite">
            {errors.length > 0 && (
              <div role="alert" className="notice"><strong>Please fix before downloading:</strong>
                <ul>{errors.map(e => <li key={e}>{e}</li>)}</ul></div>
            )}
          </div>
          <p className="hint">In the print window choose "Save as PDF" as the printer. Total in file: £{fmt(t.gross)}.</p>
        </div>
      </div>

      <aside className="notice">
        The e-invoice file uses the Peppol BIS Billing 3.0 format (UBL 2.1, GBP). We have not tested it against your customer's system, so check they can accept it before relying on it.
        This tool does not file anything with HMRC and is not tax, legal or accounting advice. Keep a copy of every invoice you issue.
      </aside>
    </>
  )
}
