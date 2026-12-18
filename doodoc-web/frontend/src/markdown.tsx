import type { ReactNode } from 'react'

/** A very small Markdown renderer for our own legal texts: # ## ### headings, paragraphs, - and 1. lists,
 * > callouts, **bold** and [links](...). It builds React elements (never HTML strings), so text cannot inject markup.
 * Links may only be https:, mailto:, tel: or in-app "#/route" links. */

export const safeHref = (h: string): string | null =>
  /^(https:\/\/|mailto:|tel:|#\/)/.test(h) ? h : null

function inline(text: string, key: string): ReactNode[] {
  const out: ReactNode[] = []
  const re = /\*\*([^*]+)\*\*|\[([^\]]+)\]\(([^)\s]+)\)/g
  let last = 0, m: RegExpExecArray | null, i = 0
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index))
    if (m[1] !== undefined) out.push(<strong key={`${key}-${i++}`}>{m[1]}</strong>)
    else {
      const href = safeHref(m[3])
      if (!href) out.push(m[2])
      else if (href.startsWith('https://')) out.push(
        <a key={`${key}-${i++}`} href={href} target="_blank" rel="noopener noreferrer">{m[2]}<span className="sr-only"> (opens in a new tab)</span></a>)
      else out.push(<a key={`${key}-${i++}`} href={href}>{m[2]}</a>)
    }
    last = m.index + m[0].length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

export function Markdown({ source }: { source: string }) {
  const lines = source.replace(/\r\n/g, '\n').split('\n')
  const blocks: ReactNode[] = []
  let k = 0
  for (let i = 0; i < lines.length;) {
    const line = lines[i]
    if (!line.trim()) { i++; continue }
    const key = `b${k++}`
    const h = /^(#{1,3}) (.*)$/.exec(line)
    if (h) {
      const Tag = (`h${h[1].length}`) as 'h1' | 'h2' | 'h3'
      blocks.push(<Tag key={key}>{inline(h[2], key)}</Tag>); i++; continue
    }
    if (line.startsWith('> ')) {
      const rows: string[] = []
      while (i < lines.length && lines[i].startsWith('>')) { rows.push(lines[i].replace(/^>\s?/, '')); i++ }
      const items = rows.filter(r => r.startsWith('- ')).map(r => r.slice(2))
      const head = rows.filter(r => !r.startsWith('- ') && r.trim())
      blocks.push(
        <aside key={key} className="keyinfo">
          {head.map((r, n) => <p key={n}>{inline(r, `${key}h${n}`)}</p>)}
          {items.length > 0 && <ul>{items.map((r, n) => <li key={n}>{inline(r, `${key}i${n}`)}</li>)}</ul>}
        </aside>)
      continue
    }
    const ul = /^- /.test(line), ol = /^\d+\. /.test(line)
    if (ul || ol) {
      const items: string[] = []
      const re = ul ? /^- (.*)$/ : /^\d+\. (.*)$/
      while (i < lines.length && re.test(lines[i])) { items.push(re.exec(lines[i])![1]); i++ }
      const lis = items.map((r, n) => <li key={n}>{inline(r, `${key}l${n}`)}</li>)
      blocks.push(ul ? <ul key={key}>{lis}</ul> : <ol key={key}>{lis}</ol>)
      continue
    }
    const para: string[] = []
    while (i < lines.length && lines[i].trim() && !/^(#{1,3} |- |\d+\. |> )/.test(lines[i])) { para.push(lines[i]); i++ }
    blocks.push(<p key={key}>{inline(para.join(' '), key)}</p>)
  }
  return <>{blocks}</>
}
