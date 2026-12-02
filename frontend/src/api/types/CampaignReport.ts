import type { Campaign } from './Campaign'
import type { Currency } from './Currency'
import type { FxSource } from './FxSource'
import type { Totals } from './Totals'

// Response of GET /api/campaigns.
export interface CampaignReport {
  start: string
  end: string
  currency: Currency
  fx_source: FxSource
  campaigns: Campaign[]
  totals: Totals
}
