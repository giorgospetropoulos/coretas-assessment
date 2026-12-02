import type { Objective } from '../../api/types'

// Values of the first step's form (the brief's inputs plus the budget split).
export interface PlanInputValues {
  objective: Objective
  daily_budget: number // EUR
  product_categories: string[]
  country: string
  google_share: number // percent for Google; Meta gets the rest
}
