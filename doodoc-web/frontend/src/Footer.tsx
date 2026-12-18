import { COMPANY, EXPLORE, LEGAL } from './company'

const year = new Date().getFullYear()

function Contacts() {
  return (
    <ul className="ft-list">
      {COMPANY.emails.map(e => (
        <li key={e.address}><span className="ft-k">{e.label}</span><a href={`mailto:${e.address}`}>{e.address}</a></li>
      ))}
      <li><span className="ft-k">Phone</span><a href={`tel:${COMPANY.phoneTel}`}>{COMPANY.phone}</a></li>
    </ul>
  )
}

function LegalLinks() {
  return <>{LEGAL.map(([r, l]) => <a key={r} href={`#${r}`}>{l}</a>)}</>
}

const Notice = () => (
  <p className="ft-small">
    <strong>General information only, not tax, legal or financial advice.</strong> DooDoc is an independent service. It is not part of,
    or endorsed by, HMRC or GOV.UK, which are the official sources.
  </p>
)

/** Full footer for the public home page. */
export function SiteFooter() {
  return (
    <footer className="ft" aria-label="Site footer">
      <div className="ft-wrap">
        <div className="ft-grid">
          <div className="ft-brand">
            <a className="ft-logo" href="#/"><img src="/logo-96.png" srcSet="/logo-96.png 1x, /logo-192.png 2x" width="40" height="40" alt="" /><span>{COMPANY.brand}</span></a>
            <p>Plain-English UK tax help for sole traders: a clear tax estimate, invoices and e-invoices, free guides to the tax system, and money tools.</p>
            <address>
              {COMPANY.operator}<br />
              {COMPANY.address.map((l, i) => <span key={l}>{l}{i < COMPANY.address.length - 1 && <br />}</span>)}
            </address>
          </div>
          <nav aria-labelledby="ft-contact"><h2 id="ft-contact">Contact us</h2><Contacts /></nav>
          <nav aria-labelledby="ft-explore">
            <h2 id="ft-explore">Explore</h2>
            <ul className="ft-list">{EXPLORE.map(([r, l]) => <li key={r}><a href={`#${r}`}>{l}</a></li>)}</ul>
          </nav>
          <div>
            <h2>Company and legal</h2>
            <dl className="ft-dl">
              <div><dt>Operated by</dt><dd>{COMPANY.operator}</dd></div>
              <div><dt>Registered in</dt><dd>{COMPANY.jurisdiction}, No. {COMPANY.number}</dd></div>
              <div><dt>Registered office</dt><dd>{COMPANY.address[0]}, {COMPANY.address[1]}</dd></div>
              <div><dt>ICO registration</dt><dd>{COMPANY.ico}</dd></div>
            </dl>
            <p className="ft-links"><LegalLinks /></p>
            <p className="ft-small"><a href={COMPANY.companiesHouse} target="_blank" rel="noopener noreferrer">View us on Companies House<span className="sr-only"> (opens in a new tab)</span></a></p>
          </div>
        </div>
      </div>
      <div className="ft-base">
        <div className="ft-wrap">
          <Notice />
          <p className="ft-small">Announcements on the Updates page are from GOV.UK and are published under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/" target="_blank" rel="noopener noreferrer">Open Government Licence v3.0<span className="sr-only"> (opens in a new tab)</span></a>.</p>
          <p className="ft-copy">© {year} {COMPANY.site} · {COMPANY.operator}</p>
        </div>
      </div>
    </footer>
  )
}

/** Slimmer footer inside the signed-out workspace. */
export function WorkspaceFooter() {
  return (
    <footer className="ft ft-compact" aria-label="Site footer">
      <div className="ft-wrap">
        <div className="ft-row">
          <p className="ft-links"><LegalLinks /></p>
          <p className="ft-links ft-mail">{COMPANY.emails.map(e => <a key={e.address} href={`mailto:${e.address}`}>{e.address}</a>)}</p>
        </div>
        <p className="ft-small">{COMPANY.operator}, registered in {COMPANY.jurisdiction}, No. {COMPANY.number}. ICO registration {COMPANY.ico}.</p>
        <p className="ft-copy">© {year} {COMPANY.site}</p>
      </div>
    </footer>
  )
}
