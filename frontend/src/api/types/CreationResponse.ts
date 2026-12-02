import type { PlatformResult } from './PlatformResult'

// Response of POST /api/campaigns.
export interface CreationResponse {
  google: PlatformResult
  meta: PlatformResult
}
