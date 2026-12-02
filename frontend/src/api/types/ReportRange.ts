import type { Currency } from './Currency'

// Date range and currency of GET /api/campaigns and GET /api/insights.
export interface ReportRange {
  start?: string // YYYY-MM-DD; omitted = backend default
  end?: string
  currency?: Currency
}
