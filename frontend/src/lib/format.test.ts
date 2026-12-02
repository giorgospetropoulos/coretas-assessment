import { describe, expect, it } from 'vitest'

import { formatConversions, formatMoney, formatNumber, formatPercent } from './format'

describe('format', () => {
  it('formats money in the given currency with 2 decimals', () => {
    expect(formatMoney(1439.65, 'EUR')).toBe('€1,439.65')
    expect(formatMoney(1439.65, 'USD')).toBe('$1,439.65')
    expect(formatMoney(0, 'EUR')).toBe('€0.00')
    expect(formatMoney(40, 'EUR')).toBe('€40.00')
  })

  it('formats a CTR ratio as a percentage', () => {
    expect(formatPercent(0.016265703864716503)).toBe('1.63%')
    expect(formatPercent(0)).toBe('0.00%')
  })

  it('formats counts with thousands separators', () => {
    expect(formatNumber(221316)).toBe('221,316')
    expect(formatNumber(0)).toBe('0')
  })

  it('shows fractional conversions with up to 2 decimals', () => {
    expect(formatConversions(36.31)).toBe('36.31')
    expect(formatConversions(14)).toBe('14')
  })
})
