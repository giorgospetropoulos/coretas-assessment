import type { Currency } from './Currency'
import type { FxSource } from './FxSource'
import type { Insight } from './Insight'

// Response of GET /api/insights.
export interface InsightsResponse {
  start: string
  end: string
  currency: Currency
  fx_source: FxSource
  insights: Insight[]
}
