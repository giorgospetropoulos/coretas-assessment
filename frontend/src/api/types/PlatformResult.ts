import type { CreationStatus } from './CreationStatus'

// Result of creating the campaign on one platform.
export interface PlatformResult {
  status: CreationStatus
  campaign_id: string
  campaign_name: string
  request_body: Record<string, unknown> | null
  error: string | null
}
