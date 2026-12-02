import type { CampaignType } from './CampaignType'
import type { Platform } from './Platform'
import type { ReportRange } from './ReportRange'

// Query of GET /api/campaigns.
export interface CampaignFilters extends ReportRange {
  platform?: Platform
  campaign_type?: CampaignType
}
