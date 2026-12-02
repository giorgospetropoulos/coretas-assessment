import type { CampaignStatus } from './CampaignStatus'
import type { CampaignType } from './CampaignType'
import type { Currency } from './Currency'
import type { Platform } from './Platform'

// One dashboard row: a campaign's metrics summed over the range, in the report currency.
export interface Campaign {
  platform: Platform
  campaign_id: string
  campaign_name: string
  campaign_type: CampaignType
  status: CampaignStatus
  spend: number
  impressions: number
  clicks: number
  ctr: number // ratio: 0.0163 = 1.63%
  conversions: number
  conversion_value: number | null // null = the platform reports no value
  currency: Currency
}
