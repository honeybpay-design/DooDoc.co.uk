import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import Tools, { Field } from './Tools'

describe('money tools page', () => {
  it('shows no validation messages before anyone types', () => {
    const out = renderToStaticMarkup(<Tools />)
    expect(out).not.toContain('role="alert"')
    expect(out).not.toContain('aria-invalid')
  })
  it('links a validation message to its input and announces it', () => {
    const out = renderToStaticMarkup(<Field id="x" label="Months" value="0" set={() => {}} hint="Help" error="Must be at least 1 month." />)
    expect(out).toContain('aria-invalid="true"')
    expect(out).toContain('aria-describedby="x-h x-e"')
    expect(out).toMatch(/<p id="x-e" role="alert" class="error">Must be at least 1 month\.<\/p>/)
  })
  it('leaves the input unlinked when there is nothing to say', () => {
    const out = renderToStaticMarkup(<Field id="x" label="Months" value="" set={() => {}} />)
    expect(out).not.toContain('aria-describedby'); expect(out).not.toContain('role="alert"')
  })
})
