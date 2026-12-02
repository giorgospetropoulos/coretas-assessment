import { describe, expect, it } from 'vitest'

import { DEFAULT_GOOGLE_SHARE, googleShareOf, splitBudget, toCents } from './budget'

// Same cases as the backend's tests/test_planning_service.py, so both sides agree.
describe('splitBudget', () => {
  it('splits by the Google share', () => {
    expect(splitBudget(100, 60)).toEqual({ google: 60, meta: 40 })
    expect(splitBudget(100, 75)).toEqual({ google: 75, meta: 25 })
  })

  it('always adds up exactly to the budget', () => {
    expect(splitBudget(99.99, 60)).toEqual({ google: 59.99, meta: 40 })
    const { google, meta } = splitBudget(123.45, 33)
    expect(toCents(google) + toCents(meta)).toBe(12345)
  })

  it('rounds Google half up to whole cents', () => {
    expect(splitBudget(0.05, 50)).toEqual({ google: 0.03, meta: 0.02 })
  })

  it('uses the backend defaults', () => {
    expect(DEFAULT_GOOGLE_SHARE).toEqual({ sales: 60, leads: 50 })
  })
})

describe('googleShareOf', () => {
  it('gives the whole-percent share of edited amounts', () => {
    expect(googleShareOf({ google: 60, meta: 40 })).toBe(60)
    expect(googleShareOf({ google: 59.99, meta: 40 })).toBe(60)
    expect(googleShareOf({ google: 0, meta: 0 })).toBe(0)
  })
})

describe('toCents', () => {
  it('removes float noise', () => {
    expect(toCents(99.99)).toBe(9999)
    expect(toCents(0.1 + 0.2)).toBe(30)
  })
})
