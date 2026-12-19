import { useState, type MouseEvent } from 'react'
import { SUPPORT_EMAIL } from './company'

const WORD = 'DELETE'
/** Sign in again (asks for the password even if the provider remembers us) and come back to the Account page. */
export const REAUTH_URL = '/v1/auth/login?reauth=1&next=%2Faccount'

async function post(url: string): Promise<{ ok: boolean; json: any }> {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ confirm: WORD }) })
  return { ok: res.ok, json: await res.json().catch(() => ({})) }
}

/** The server answers 403 reauth_required when the last sign-in is more than 10 minutes old. */
export const needsSignIn = (json: any) => json?.detail?.code === 'reauth_required'

export function SignInAgain() {
  return (
    <p role="alert" className="notice">
      For your security, please sign in again before you do this. <a className="btn btn-outline" href={REAUTH_URL}>Sign in again</a>
      {' '}Then come back to this page and press the button again.
    </p>
  )
}

function Confirm({ id, value, set }: { id: string; value: string; set: (v: string) => void }) {
  return (<>
    <label htmlFor={id}>Type {WORD} to confirm</label>
    <input id={id} autoComplete="off" value={value} onChange={e => set(e.target.value)} />
  </>)
}

/** Download, erase and delete: the member's control over their own data. The server does the work and re-checks the confirmation. */
export default function DataControls({ paid, onErased, onDeleted }: { paid: boolean; onErased: () => void; onDeleted: () => void }) {
  const [eraseWord, setEraseWord] = useState('')
  const [delWord, setDelWord] = useState('')
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [again, setAgain] = useState(false)

  async function erase() {
    setBusy(true); setMsg('')
    const r = await post('/v1/account/erase')
    setBusy(false)
    if (needsSignIn(r.json)) { setAgain(true); return }
    if (!r.ok) { setMsg(typeof r.json?.detail === 'string' ? r.json.detail : 'We could not erase your data. Please try again.'); return }
    const e = r.json.erased
    setEraseWord(''); setMsg(`Erased ${e.transactions} income and spending entries and ${e.invoices} saved invoices.`); onErased()
  }
  async function remove() {
    setBusy(true); setMsg('')
    const r = await post('/v1/account/delete')
    setBusy(false)
    if (needsSignIn(r.json)) { setAgain(true); return }
    if (!r.ok) { setMsg(typeof r.json?.detail === 'string' ? r.json.detail : 'We could not delete your account. Please try again.'); return }
    onDeleted()
  }

  /** Downloads are plain links, so ask first: if the sign-in is too old, show the prompt instead of a bare error page. */
  async function download(e: MouseEvent<HTMLAnchorElement>, url: string) {
    e.preventDefault()
    setMsg('')
    const ok = await fetch('/v1/account/recent-sign-in').then(r => r.ok ? r.json() : null).then(d => d?.recent === true).catch(() => false)
    if (!ok) { setAgain(true); return }
    setAgain(false); window.location.assign(url)
  }

  return (
    <section className="card" aria-labelledby="acct-data">
      <h2 id="acct-data">Your data</h2>
      <p>Your income, spending, invoices and documents are yours. You can take a copy, erase them, or delete your account whenever you like, on any plan.</p>

      <h3>Download a copy</h3>
      <div className="acct-actions">
        <a className="btn btn-outline" href="/v1/account/export" download onClick={e => download(e, '/v1/account/export')}>Everything (JSON file)</a>
        <a className="btn btn-outline" href="/v1/account/export/transactions.csv" download onClick={e => download(e, '/v1/account/export/transactions.csv')}>Income and spending (spreadsheet)</a>
      </div>
      <div aria-live="assertive">{again && <SignInAgain />}</div>

      <details className="acct-danger">
        <summary>Erase my income, spending and invoices</summary>
        <p>This permanently deletes everything you added or imported, and every saved invoice. Your account and membership stay as they are. It cannot be undone, so download a copy first if you want one.</p>
        <Confirm id="erase-word" value={eraseWord} set={setEraseWord} />
        <button type="button" onClick={erase} disabled={busy || eraseWord.trim() !== WORD}>Erase my data</button>
      </details>

      <details className="acct-danger">
        <summary>Delete my account</summary>
        <p>This permanently deletes your account and everything in it, and signs you out. It cannot be undone.</p>
        <ul>
          {paid && <li><strong>Your paid membership ends immediately.</strong> Nothing is refunded automatically, and you will not be charged again. If you are within your 14-day right to cancel, see our refund policy or email <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>.</li>}
          <li>We must keep a record of payments and of what you agreed to for 6 years, as tax and consumer law require. It contains no income, spending, invoice or document details.</li>
          <li>Your sign-in with Microsoft is held by Microsoft. To have that removed as well, email <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>.</li>
        </ul>
        <Confirm id="delete-word" value={delWord} set={setDelWord} />
        <button type="button" onClick={remove} disabled={busy || delWord.trim() !== WORD}>Delete my account</button>
      </details>
      <div aria-live="polite" role="status">{msg && <p className="hint">{msg}</p>}</div>
    </section>
  )
}
