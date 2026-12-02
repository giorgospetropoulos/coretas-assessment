import type { CreationResponse } from '../../api/types'

export interface CreationResultProps {
  result: CreationResponse
  onClose: () => void
}
