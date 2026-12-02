// Server data for the dashboard, cached by TanStack Query.
// The filters are part of the query key: changing one refetches, and switching back to an
// earlier combination shows the cached result immediately.
import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { getCampaigns, getInsights } from '../api/endpoints'
import type { CampaignFilters, ReportRange } from '../api/types'

export const CAMPAIGNS_KEY = 'campaigns'
export const INSIGHTS_KEY = 'insights'

export function useCampaigns(filters: CampaignFilters) {
  return useQuery({
    queryKey: [CAMPAIGNS_KEY, filters],
    queryFn: () => getCampaigns(filters),
    placeholderData: keepPreviousData, // keep showing the last table while the next loads
  })
}

/** Insights for the same range and currency as the table (all campaigns, no type filter). */
export function useInsights({ start, end, currency }: ReportRange) {
  const range = { start, end, currency }
  return useQuery({
    queryKey: [INSIGHTS_KEY, range],
    queryFn: () => getInsights(range),
    placeholderData: keepPreviousData,
  })
}
