import type { CampaignReport, Insight } from '../../api/types'

export interface CampaignTableProps {
  report?: CampaignReport
  insights: Insight[] // used to mark flagged campaigns
  loading: boolean
}
