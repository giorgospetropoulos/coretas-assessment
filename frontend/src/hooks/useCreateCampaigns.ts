// Mutations of the Create Campaigns flow.
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { createCampaigns, createPlan } from '../api/endpoints'
import type { CreateCampaignsVariables, PlanRequest } from '../api/types'
import { CAMPAIGNS_KEY, INSIGHTS_KEY } from './useDashboard'

export function useGeneratePlan() {
  return useMutation({ mutationFn: (body: PlanRequest) => createPlan(body) })
}

/** "Create All". On success the dashboard reloads, so the new campaigns appear. */
export function useCreateCampaigns() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ plan, simulateFailure }: CreateCampaignsVariables) =>
      createCampaigns(plan, simulateFailure),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: [CAMPAIGNS_KEY] }),
        queryClient.invalidateQueries({ queryKey: [INSIGHTS_KEY] }),
      ])
    },
  })
}
