import { COMPANY, SUPPORT_EMAIL } from './company'
import { fill, TEXTS } from './legal/fill'
import { Markdown } from './markdown'
import { LEGAL_REVIEWED } from './plans'

export type Doc = 'privacy' | 'terms' | 'refunds' | 'complaints' | 'accessibility'

const mail = <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>

export default function Legal({ doc }: { doc: Doc }) {
  if (doc !== 'accessibility') return (
    <>
      {!LEGAL_REVIEWED && (
        <aside className="notice" role="status">
          <strong>Awaiting final legal review.</strong> This page is complete, but a solicitor has not yet signed it off. Paid membership
          opens only after that. Questions? Email {mail}.
        </aside>
      )}
      <Markdown source={fill(TEXTS[doc])} />
    </>
  )
  return (
    <>
      <h1>Accessibility</h1>
      <p className="lead">We want {COMPANY.site} to be easy to use for everyone.</p>
      <section className="card"><h2>What we do</h2>
        <ul>
          <li>The site works with a keyboard, and has visible focus outlines and "skip to content" links.</li>
          <li>It is built to work on phones, tablets and computers, and you can zoom the text.</li>
          <li>Animations switch off automatically if your device is set to reduce motion.</li>
          <li>Links that open GOV.UK or other sites in a new tab say so for screen reader users.</li>
        </ul>
      </section>
      <section className="card"><h2>Where we are</h2>
        <p>We aim to meet the Web Content Accessibility Guidelines (WCAG) 2.2 level AA. We have not yet had an independent accessibility audit, so there may be problems we have not found.</p>
      </section>
      <p>If you have trouble using any part of the site, or need information in another format, email {mail} and tell us what you were trying to do. If you are not happy with our reply, you can contact the <a href="https://www.equalityadvisoryservice.com" target="_blank" rel="noopener noreferrer">Equality Advisory and Support Service<span className="sr-only"> (opens in a new tab)</span></a>.</p>
    </>
  )
}
