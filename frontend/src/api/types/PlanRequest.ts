import type { Objective } from './Objective'

// Body of POST /api/plans: the modal's inputs.
export interface PlanRequest {
  objective: Objective
  daily_budget: number // EUR
  product_categories: string[]
  country?: string // default GR
  google_share?: number // 1-99 percent for Google; Meta gets the rest
}
