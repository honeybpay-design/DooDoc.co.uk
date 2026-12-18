import { useMemo, useState } from 'react'
import { gbp } from './money'
import {
  UNIT_LABEL, addDays, buildUbl, emptyLine, emptyParty, fileSafe, fmt, isoDate, penceOf, parseQty, totals, validate,
  type Invoice, type Line, type Party,
} from './einvoice'

const pounds = (p: number) => gbp(p / 100)

function Text(props: { id: string; label: string; value: string; set: (v: string) => void; type?: string; hint?: string; auto?: string }) {
  return (<>
    <label htmlFor={props.id}>{props.label}</label>
    <input id={props.id} type={props.type ?? 'text'} autoComplete={props.auto ?? 'off'} value={props.value} onChange={e => props.set(e.target.value)} />
    {props.hint && <p className="hint">{props.hint}</p>}
  </>)
}

function PartyFields({ id, title, p, set, vat }: { id: string; title: string; p: Party; set: (p: Party) => void; vat?: boolean }) {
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
      {vat && <Text id={`${id}-v`} label="VAT number (only if VAT registered)" value={p.vatId} set={u('vatId')} />}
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

export default function Invoices() {
  const today = isoDate(new Date())
  const [inv, setInv] = useState<Invoice>({
    number: '', issueDate: today, dueDate: addDays(today, 30), buyerRef: '', note: '', vatRate: 0,
    seller: emptyParty(), buyer: emptyParty(), lines: [emptyLine()], accountName: '', sortCode: '', accountNumber: '',
  })
  const [errors, setErrors] = useState<string[]>([])
  const t = useMemo(() => totals(inv), [inv])
  const up = (patch: Partial<Invoice>) => setInv(v => ({ ...v, ...patch }))
  const setLine = (i: number, patch: Partial<Line>) => up({ lines: inv.lines.map((l, j) => (j === i ? { ...l, ...patch } : l)) })

  function run(kind: 'xml' | 'print') {
    const e = validate(inv)
    setErrors(e)
    if (e.length) { document.getElementById('inv-errors')?.focus(); return }
    if (kind === 'xml') download(`${fileSafe(inv.number)}.xml`, buildUbl(inv), 'application/xml')
    else window.print()
  }

  return (
    <>
      <h1>Invoices</h1>
      <p className="lead">Create a professional invoice, print it or save it as a PDF, and download it as an e-invoice file (Peppol BIS Billing 3.0, UBL XML) for customers who ask for one. It is all worked out in your browser and nothing you type is stored.</p>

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
            <select id="i-vat" value={inv.vatRate} onChange={e => up({ vatRate: Number(e.target.value) as 0 | 20 })}>
              <option value={0}>Not VAT registered (no VAT added)</option>
              <option value={20}>VAT registered: add 20% standard rate</option>
            </select>
          </fieldset>

          <PartyFields id="s" title="From (you)" p={inv.seller} set={p => up({ seller: p })} vat={inv.vatRate > 0} />
          <PartyFields id="b" title="To (your customer)" p={inv.buyer} set={p => up({ buyer: p })} />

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
                  {h === 'From' && inv.vatRate > 0 && inv.seller.vatId && <><br />VAT no. {inv.seller.vatId}</>}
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
                {inv.vatRate > 0 && <tr><th scope="row" colSpan={3}>VAT at {inv.vatRate}%</th><td>{pounds(t.vat)}</td></tr>}
                <tr className="total"><th scope="row" colSpan={3}>Total due</th><td>{pounds(t.gross)}</td></tr>
              </tfoot>
            </table>
            {inv.vatRate === 0 && <p className="hint">Not VAT registered: no VAT charged.</p>}
            {inv.sortCode && inv.accountNumber && (
              <p><strong>Pay by bank transfer</strong><br />{inv.accountName && <>{inv.accountName}<br /></>}Sort code {inv.sortCode} · Account {inv.accountNumber}<br />Use reference {inv.number || 'the invoice number'}</p>
            )}
            {inv.note && <p>{inv.note}</p>}
          </section>

          <div className="inv-actions">
            <button type="button" onClick={() => run('print')}>Print or save as PDF</button>
            <button type="button" onClick={() => run('xml')}>Download e-invoice (XML)</button>
          </div>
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
