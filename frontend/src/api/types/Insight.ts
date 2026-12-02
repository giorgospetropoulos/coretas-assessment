import type { InsightRule } from './InsightRule'
import type { Platform } from './Platform'

export interface Insight {
  rule: InsightRule
  platform: Platform
  campaign_id: string
  campaign_name: string
  issue: string
  suggestion: string
  reason: string
}
