import { useEffect, useState } from 'react'

type Meta = { slug: string; title: string; summary: string; tier: string; minutes: number; locked: boolean }
type Block = { type: 'h' | 'p' | 'ul' | 'note'; text?: string; items?: string[] }
type Lesson = Meta & { reviewed: string; blocks: Block[]; sources: { title: string; url: string }[] }
const TIER: Record<string, string> = { free: 'Free', standard: 'Standard', pro: 'Pro' }

export default function Learn() {
  const [list, setList] = useState<Meta[] | null>(null)
  const [open, setOpen] = useState<Lesson | null>(null)
  const [locked, setLocked] = useState<Meta | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    fetch('/v1/academy/lessons').then(r => r.json()).then(d => setList(d.lessons)).catch(() => setError('Could not load lessons. Please try again.'))
  }, [])

  async function view(m: Meta) {
    setOpen(null); setLocked(null); setError('')
    const res = await fetch(`/v1/academy/lessons/${m.slug}`)
    if (res.status === 402) { setLocked(m); return }
    if (!res.ok) { setError('Could not load that lesson.'); return }
    setOpen(await res.json())
    window.scrollTo(0, 0)
  }

  if (open) return (
    <article>
      <p><button className="link" onClick={() => setOpen(null)}>← All lessons</button></p>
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
      <h1>Learn</h1>
      <p className="lead">Plain-English lessons on UK tax and money habits for the self-employed. Each lesson links to official sources and shows when it was last reviewed.</p>
      {error && <p role="alert" className="error">{error}</p>}
      {locked && (
        <section className="card" role="status">
          <h2>{locked.title}</h2>
          <p>This lesson is part of <strong>{TIER[locked.tier]}</strong> membership.</p>
          <p><a href="#/pricing">See membership options →</a></p>
          <button className="link" onClick={() => setLocked(null)}>Close</button>
        </section>
      )}
      <ul className="lessons">
        {list?.map(m => (
          <li key={m.slug}>
            <button className="lesson" onClick={() => view(m)}>
              <span className={`badge ${m.tier}`}>{TIER[m.tier]}{m.locked ? ' · members' : ''}</span>
              <strong>{m.title}</strong>
              <span>{m.summary}</span>
              <small>{m.minutes} min</small>
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}
