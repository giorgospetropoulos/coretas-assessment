import type { BudgetSplit } from './BudgetSplit'
import type { Objective } from './Objective'

// The platform-agnostic media plan (as in the brief). Amounts in EUR.
export interface MediaPlan {
  objective: Objective
  daily_budget: number
  geo: string[]
  product_categories: string[]
  budget_split: BudgetSplit
  creative: {
    headlines: string[]
    descriptions: string[]
    primary_text: string
  }
  keywords: string[]
}
