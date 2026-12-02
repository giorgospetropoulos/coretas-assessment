import type { CreationResponse, MediaPlan } from '../../api/types'

export interface PlanPreviewFormProps {
  plan: MediaPlan
  onBack: () => void
  onCreated: (result: CreationResponse) => void
}
