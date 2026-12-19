import { describe, expect, it } from 'vitest'
import { confirmLeave, MESSAGE, setUnsavedGuard } from './unsaved'

describe('unsaved changes guard', () => {
  it('lets you leave when nothing is unsaved and never asks', () => {
    setUnsavedGuard(() => false)
    expect(confirmLeave(() => { throw new Error('should not ask') })).toBe(true)
    setUnsavedGuard(null)
    expect(confirmLeave(() => { throw new Error('should not ask') })).toBe(true)
  })
  it('asks first when something is unsaved, and stays when you say no', () => {
    let asked = ''
    setUnsavedGuard(() => true)
    expect(confirmLeave(m => { asked = m; return false })).toBe(false)
    expect(asked).toBe(MESSAGE)
    expect(confirmLeave(() => true)).toBe(true)   // choosing to discard clears the guard
    expect(confirmLeave(() => { throw new Error('guard should be gone') })).toBe(true)
  })
})
