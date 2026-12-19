import { useEffect, useState } from 'react'

type Meta = { slug: string; title: string; summary: string; tier: string; minutes: number; locked: boolean; group?: string | null }
type Block = { type: 'h' | 'p' | 'ul' | 'note'; text?: string; items?: string[] }
type Lesson = Meta & { reviewed: string; blocks: Block[]; sources: { title: string; url: string }[] }
const TIER: Record<string, string> = { free: 'Free', standard: 'Plus', pro: 'Pro' }

type Props = { track?: string; base?: string; slug?: string; title?: string; lead?: string; back?: string }
const DEFAULT_LEAD = 'Plain-English lessons on UK tax and money habits for the self-employed. Each lesson links to official sources and shows when it was last reviewed.'

export default function Learn({ track = 'core', base = '/learn', slug, title = 'Learn', lead = DEFAULT_LEAD, back = '← All lessons' }: Props) {
  const [list, setList] = useState<Meta[] | null>(null)
  const [open, setOpen] = useState<Lesson | null>(null)
  const [locked, setLocked] = useState<Meta | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    fetch(`/v1/academy/lessons?track=${encodeURIComponent(track)}`).then(r => r.json()).then(d => setList(d.lessons)).catch(() => setError('Could not load lessons. Please try again.'))
  }, [track])

  // The address names the lesson, so a reload or a shared link opens it. The server decides whether this visitor may read it.
  useEffect(() => {
    setOpen(null); setLocked(null); setError('')
    if (!slug) return
    let live = true
    setLoading(true)
    fetch(`/v1/academy/lessons/${encodeURIComponent(slug)}`).then(async res => {
      if (!live) return
      if (res.status === 402) { const d = await res.json().catch(() => ({})); setLocked({ slug, title: '', summary: '', tier: d?.detail?.tier_required ?? 'standard', minutes: 0, locked: true }); return }
      if (res.status === 404) { setError('We could not find that lesson.'); return }
      if (!res.ok) { setError('Could not load that lesson.'); return }
      setOpen(await res.json()); window.scrollTo(0, 0)
    }).catch(() => live && setError('Could not load that lesson.')).finally(() => live && setLoading(false))
    return () => { live = false }
  }, [slug])

  const lockedTitle = locked ? (list?.find(m => m.slug === locked.slug)?.title ?? 'This lesson') : ''

  if (open) return (
    <article>
      <p><a href={`#${base}`}>{back}</a></p>
      <h1>{open.title}</h1>
      <p className="hint">{TIER[open.tier]} · {open.minutes} min read · reviewed {open.reviewed}</p>
      {open.blocks.map((b, i) => b.type === 'h' ? <h2 key={i}>{b.text}</h2>
        : b.type === 'ul' ? <ul key={i}>{b.items!.map(x => <li key={x}>{x}</li>)}</ul>
        : b.type === 'note' ? <aside key={i} className="notice">{b.text}</aside> : <p key={i}>{b.text}</p>)}
      <h3>Official sources</h3>
      <ul>{open.sources.map(s => <li key={s.url}><a href={s.url} target="_blank" rel="noopener noreferrer">{s.title}</a></li>)}</ul>
      <aside className="notice">General information only, not tax, legal or financial advice. Rules change, so check the official sources.</aside>
    </article>
  )

  return (
    <>
      <h1>{title}</h1>
      <p className="lead">{lead}</p>
      {error && <p role="alert" className="error">{error}</p>}
      {loading && <p>Loading…</p>}
      {locked && (
        <section className="card" role="status">
          <h2>{lockedTitle}</h2>
          <p>This lesson is part of <strong>{TIER[locked.tier]}</strong> membership.</p>
          <p><a className="btn btn-primary" href="#/pricing">Upgrade to read it →</a></p>
          <a href={`#${base}`}>Back to all lessons</a>
        </section>
      )}
      {(() => {
        const groups = [...new Set((list ?? []).map(m => m.group ?? ''))]
        return groups.map(g => (
          <section key={g} aria-label={g || undefined}>
            {g && <h2 className="group-h">{g}</h2>}
            <ul className="lessons">
              {list!.filter(m => (m.group ?? '') === g).map(m => (
                <li key={m.slug}>
                  <a className="lesson" href={`#${base}/${m.slug}`}>
                    <span className={`badge ${m.tier}`}>{TIER[m.tier]}{m.locked ? ' · members' : ''}</span>
                    <strong>{m.title}</strong>
                    <span>{m.summary}</span>
                    <small>{m.minutes} min</small>
                  </a>
                </li>
              ))}
            </ul>
          </section>
        ))
      })()}
    </>
  )
}
