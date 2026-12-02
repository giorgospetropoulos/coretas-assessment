// Builders for test data shaped like the API's responses.
import type { Campaign, CampaignReport, Insight } from '../api/types'

export function campaign(overrides: Partial<Campaign> = {}): Campaign {
  return {
    platform: 'google',
    campaign_id: 'g1',
    campaign_name: 'PMax | Running Shoes',
    campaign_type: 'pmax',
    status: 'active',
    spend: 100,
    impressions: 10000,
    clicks: 200,
    ctr: 0.02,
    conversions: 10,
    conversion_value: 500,
    currency: 'EUR',
    ...overrides,
  }
}

export function report(campaigns: Campaign[], overrides: Partial<CampaignReport> = {}): CampaignReport {
  const impressions = campaigns.reduce((sum, c) => sum + c.impressions, 0)
  const clicks = campaigns.reduce((sum, c) => sum + c.clicks, 0)
  return {
    start: '2026-11-23',
    end: '2026-11-29',
    currency: 'EUR',
    fx_source: 'ecb',
    campaigns,
    totals: {
      spend: campaigns.reduce((sum, c) => sum + c.spend, 0),
      impressions,
      clicks,
      ctr: impressions ? clicks / impressions : 0,
      conversion_value: campaigns.reduce((sum, c) => sum + (c.conversion_value ?? 0), 0),
      currency: 'EUR',
    },
    ...overrides,
  }
}

export function insight(overrides: Partial<Insight> = {}): Insight {
  return {
    rule: 'low_ctr',
    platform: 'meta',
    campaign_id: 'm1',
    campaign_name: 'Sales | Fitness Apparel | Broad',
    issue: 'Low CTR on Meta',
    suggestion: "Refresh the creative or narrow the targeting of 'Sales | Fitness Apparel | Broad'",
    reason: 'CTR 0.30% vs Meta average 0.98% over 2026-11-23..2026-11-29 (221,316 impressions)',
    ...overrides,
  }
}
