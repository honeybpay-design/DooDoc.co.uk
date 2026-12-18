import { describe, expect, it } from 'vitest'
import { budgetSplit, emergencyFund, monthsToGoal, savingsPlan, taxReserve, toPence } from './planners'

describe('tools', () => {
  it('converts pounds to pence without drift', () => { expect(toPence('0.07')).toBe(7); expect(toPence('1200.50')).toBe(120050) })
  it('plans a savings goal, rounding up so the goal is met', () => {
    expect(savingsPlan(600000, 150000, 9).monthly).toBe(50000)
    expect(savingsPlan(100000, 0, 3).monthly).toBe(33334)
    expect(savingsPlan(100000, 200000, 3).monthly).toBe(0)
    expect(savingsPlan(100, 0, 0).note).toBeTruthy()
  })
  it('works out months to a goal', () => {
    expect(monthsToGoal(100000, 0, 30000)).toBe(4)
    expect(monthsToGoal(100000, 100000, 0)).toBe(0)
    expect(monthsToGoal(100000, 0, 0)).toBeNull()
  })
  it('sizes an emergency fund', () => { expect(emergencyFund(150000, 3, 200000)).toEqual({ target: 450000, gap: 250000 }) })
  it('splits a budget exactly, with no penny lost', () => {
    const s = budgetSplit(250001)
    expect(s.needs + s.wants + s.savings).toBe(250001)
    expect(budgetSplit(300000)).toEqual({ needs: 150000, wants: 90000, savings: 60000 })
  })
  it('plans a tax reserve', () => {
    expect(taxReserve(453180, 0, 12).monthly).toBe(37765) // matches the £377.65 blueprint example
    expect(taxReserve(453180, 453180, 6).monthly).toBe(0)
  })
})
