// One function per backend endpoint.
import { request } from './client'
import type {
  CampaignFilters,
  CampaignReport,
  CreationResponse,
  FailureSetting,
  InsightsResponse,
  MediaPlan,
  PlanRequest,
  PlanResponse,
  ReportRange,
} from './types'

export function getCampaigns(filters: CampaignFilters = {}): Promise<CampaignReport> {
  return request('/api/campaigns', { query: { ...filters } })
}

export function getInsights(range: ReportRange = {}): Promise<InsightsResponse> {
  return request('/api/insights', { query: { ...range } })
}

export function createPlan(body: PlanRequest): Promise<PlanResponse> {
  return request('/api/plans', { method: 'POST', body })
}

export function createCampaigns(
  plan: MediaPlan,
  simulateFailure?: FailureSetting,
): Promise<CreationResponse> {
  return request('/api/campaigns', {
    method: 'POST',
    query: { simulate_failure: simulateFailure },
    body: plan,
  })
}
