// Display formatting. Numbers arrive from the API already in the selected currency.
import type { Currency } from '../api/types'

const LOCALE = 'en-US'

const moneyFormats: Record<Currency, Intl.NumberFormat> = {
  EUR: new Intl.NumberFormat(LOCALE, { style: 'currency', currency: 'EUR' }),
  USD: new Intl.NumberFormat(LOCALE, { style: 'currency', currency: 'USD' }),
}
const wholeNumber = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 })
const upToTwoDecimals = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 2 })

/** 1439.65, "EUR" -> "€1,439.65" */
export function formatMoney(amount: number, currency: Currency): string {
  return moneyFormats[currency].format(amount)
}

/** CTR ratio 0.0163 -> "1.63%" */
export function formatPercent(ratio: number): string {
  return `${(ratio * 100).toFixed(2)}%`
}

/** 221316 -> "221,316" */
export function formatNumber(value: number): string {
  return wholeNumber.format(value)
}

/** Fractional conversions (Google attribution): 36.31 -> "36.31", 14 -> "14" */
export function formatConversions(value: number): string {
  return upToTwoDecimals.format(value)
}
