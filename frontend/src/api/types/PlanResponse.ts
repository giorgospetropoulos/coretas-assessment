import type { MediaPlan } from './MediaPlan'

// Response of POST /api/plans.
export interface PlanResponse {
  plan: MediaPlan
  source: 'rules'
}
