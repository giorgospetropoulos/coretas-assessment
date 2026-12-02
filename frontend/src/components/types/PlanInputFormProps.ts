import type { MediaPlan } from '../../api/types'
import type { PlanInputValues } from './PlanInputValues'

export interface PlanInputFormProps {
  initialValues?: PlanInputValues // kept when the user goes back from the preview
  onGenerated: (plan: MediaPlan, inputs: PlanInputValues) => void
}
