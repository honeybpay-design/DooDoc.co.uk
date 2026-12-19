import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { CountUp, countAt } from './motion'

const money = (n: number) => `£${n.toFixed(2)}`

describe('CountUp', () => {
  it('renders the real final value on first paint / server render, in both the visible and the screen-reader text', () => {
    const out = renderToStaticMarkup(<CountUp to={594.32} format={money} />)
    expect(out).toBe('<span aria-hidden="true">£594.32</span><span class="sr-only">£594.32</span>')
  })
  it('hides the animating number from assistive tech and exposes the true value as text', () => {
    const out = renderToStaticMarkup(<CountUp to={1200} format={money} />)
    expect(out).toContain('aria-hidden="true"')
    expect(out).toContain('<span class="sr-only">£1200.00</span>')
  })
  it('lands exactly on the target and never overshoots it', () => {
    expect(countAt(594.32, 1)).toBe(594.32)
    expect(countAt(594.32, 7)).toBe(594.32)
    expect(countAt(594.32, 0)).toBe(0)
    let last = 0
    for (let p = 0; p <= 1; p += 0.05) { const v = countAt(594.32, p); expect(v).toBeGreaterThanOrEqual(last); expect(v).toBeLessThanOrEqual(594.32); last = v }
  })
})
