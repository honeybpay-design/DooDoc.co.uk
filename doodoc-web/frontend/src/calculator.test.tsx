import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import Calculator, { LossNotice, Split } from './Calculator'

describe('calculator page', () => {
  it('shows a placeholder before any estimate and keeps the form first', () => {
    const out = renderToStaticMarkup(<Calculator />)
    expect(out).toContain('calc-grid')
    expect(out).toContain('Your estimate will appear here')
    expect(out.indexOf('<form')).toBeLessThan(out.indexOf('Your estimate will appear here'))
  })
})

describe('where the profit goes', () => {
  it('shows the amounts as text, so the bar is never the only source', () => {
    const out = renderToStaticMarkup(<Split profit={40000} incomeTax={5486} ni={1645.8} />)
    expect(out).toContain('Income Tax £5,486.00')
    expect(out).toContain('Class 4 NI £1,645.80')
    expect(out).toContain('Left after this tax £32,868.20')
    expect(out).toContain('aria-hidden="true"')
  })
  it('keeps every segment within 0 to 100 percent and draws nothing without a profit', () => {
    const widths = [...renderToStaticMarkup(<Split profit={100} incomeTax={150} ni={-5} />).matchAll(/width:([\d.]+)%/g)].map(m => Number(m[1]))
    expect(widths.every(w => w >= 0 && w <= 100)).toBe(true)
    expect(renderToStaticMarkup(<Split profit={0} incomeTax={0} ni={0} />)).toBe('')
  })
})

describe('loss explanation', () => {
  it('explains that no tax is due on a loss and that it may be carried forward, without inventing figures', () => {
    const out = renderToStaticMarkup(<LossNotice loss="4500.50" />)
    expect(out).toContain('role="status"')
    expect(out).toContain('£4,500.50 more than your income')
    expect(out).toContain('No Income Tax or Class 4 National Insurance is due on a loss')
    expect(out).toContain('carry the loss forward against future profits of the same trade')
    expect(out).toContain('check')
  })
})
