import { useCallback, useEffect, useState } from 'react'
import { ago, isNew, safeGovUrl, type Feed, type Item } from './govfeed'

const REFRESH_MS = 10 * 60 * 1000

/** Loads the feed, then re-checks every 10 minutes and whenever the tab comes back into view. */
function useUpdates(limit: number) {
  const [feed, setFeed] = useState<Feed | null>(null)
  const [error, setError] = useState(false)
  const load = useCallback(() => {
    fetch(`/v1/updates?limit=${limit}`)
      .then(r => { if (!r.ok) throw new Error(String(r.status)); return r.json() })
      .then((d: Feed) => { setFeed(d); setError(false) })
      .catch(() => setError(true))
  }, [limit])
  useEffect(() => {
    load()
    const t = window.setInterval(load, REFRESH_MS)
    const vis = () => { if (document.visibilityState === 'visible') load() }
    document.addEventListener('visibilitychange', vis)
    return () => { window.clearInterval(t); document.removeEventListener('visibilitychange', vis) }
  }, [load])
  return { feed, error }
}

function Row({ i }: { i: Item }) {
  const fresh = isNew(i.published)
  return (
    <li className="upd-item">
      <span className="upd-meta">
        <span className={`badge upd-${i.source}`}>{i.source_name}</span>
        <span className="upd-kind">{i.kind}</span>
        {fresh && <span className="upd-new">New</span>}
        <time dateTime={i.published}>{ago(i.published)}</time>
      </span>
      <strong>{safeGovUrl(i.url) ? <a href={i.url} target="_blank" rel="noopener noreferrer">{i.title}<span className="sr-only"> (opens GOV.UK in a new tab)</span></a> : i.title}</strong>
      {i.summary && <span className="upd-sum">{i.summary}</span>}
    </li>
  )
}

export default function Updates() {
  const { feed, error } = useUpdates(60)
  const [source, setSource] = useState<string>('')
  const [shown, setShown] = useState(12)
  const all = feed?.items ?? []
  const items = all.filter(i => !source || i.source === source)

  return (
    <>
      <h1>Tax and money updates</h1>
      <p className="lead">The latest official announcements from HMRC and HM Treasury on GOV.UK. This page checks for new ones automatically, so you do not need to refresh it.</p>

      <div role="group" aria-label="Filter by source" className="upd-filters">
        <button aria-pressed={source === ''} onClick={() => { setSource(''); setShown(12) }}>All</button>
        {feed?.sources.map(s => (
          <button key={s.key} aria-pressed={source === s.key} onClick={() => { setSource(s.key); setShown(12) }}>{s.topic}: {s.name}</button>
        ))}
      </div>

      <div aria-live="polite">
        {error && !feed && <p role="alert" className="error">We could not load the latest updates just now. Please try again in a few minutes, or read them directly on <a href="https://www.gov.uk/government/organisations/hm-revenue-customs">GOV.UK</a>.</p>}
        {feed && feed.unavailable.length > 0 && <p className="hint">Some sources are temporarily unavailable, so this list may be missing recent items.</p>}
        {!feed && !error && <p className="hint">Loading the latest announcements…</p>}
      </div>

      <ul className="upd-list">
        {items.slice(0, shown).map(i => <Row key={i.id} i={i} />)}
      </ul>
      {feed && items.length === 0 && <p>No announcements to show.</p>}
      {items.length > shown && <button onClick={() => setShown(n => n + 12)}>Show more</button>}

      <aside className="notice">
        <strong>These are summaries, not advice.</strong> Always read the full announcement on GOV.UK before acting. An announcement is not always a change to the rules that applies to you.
        {feed?.checked_at && <> Last checked {new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(feed.checked_at))}.</>}
        {' '}{feed?.licence ?? 'Contains public sector information licensed under the Open Government Licence v3.0.'}
      </aside>
    </>
  )
}

/** Compact "latest" block for the workspace overview. */
export function LatestUpdates() {
  const { feed, error } = useUpdates(3)
  const items = feed?.items ?? []
  return (
    <section aria-labelledby="ws-upd">
      <h2 className="ws-h" id="ws-upd">Latest from GOV.UK</h2>
      {error && !feed && <p className="hint">Updates are unavailable right now.</p>}
      <ul className="upd-list upd-compact">{items.map(i => <Row key={i.id} i={i} />)}</ul>
      <p><a href="#/updates">All tax and money updates →</a></p>
    </section>
  )
}
