import type { Currency } from './Currency'

// Totals row of the campaigns shown.
export interface Totals {
  spend: number
  impressions: number
  clicks: number
  ctr: number
  conversion_value: number // reported values (money) only
  currency: Currency
}
