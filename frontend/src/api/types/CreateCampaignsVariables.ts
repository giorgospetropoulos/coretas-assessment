import type { FailureSetting } from './FailureSetting'
import type { MediaPlan } from './MediaPlan'

// Arguments of the "Create All" call: the (possibly edited) plan and an optional failure.
export interface CreateCampaignsVariables {
  plan: MediaPlan
  simulateFailure?: FailureSetting // omitted = the server's SIMULATE_FAILURE setting
}
