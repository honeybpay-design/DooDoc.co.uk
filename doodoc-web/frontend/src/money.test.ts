import { describe, expect, it } from 'vitest'
import { gbp, parseAmount } from './money'

describe('parseAmount', () => {
  it('accepts common UK formats', () => {
    expect(parseAmount('40,000')).toBe('40000.00')
    expect(parseAmount('£1200.5')).toBe('1200.50')
    expect(parseAmount('0')).toBe('0.00')
  })
  it('rejects invalid input', () => {
    for (const bad of ['', '-5', '1.005', 'abc', '1e5']) expect(parseAmount(bad)).toBeNull()
  })
})
describe('gbp', () => { it('formats pounds', () => expect(gbp('4531.80')).toBe('£4,531.80')) })
