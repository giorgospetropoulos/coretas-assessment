import type { Objective } from '../../api/types'

// Values of the preview form: every plan field, with the split as a Google share.
export interface PlanPreviewValues {
  objective: Objective
  daily_budget: number
  google_share: number
  geo: string[]
  product_categories: string[]
  creative: {
    headlines: string[]
    descriptions: string[]
    primary_text: string
  }
  keywords: string[]
  simulate_failure: '' | 'google' | 'meta' | 'both' // '' = the server's setting
}
