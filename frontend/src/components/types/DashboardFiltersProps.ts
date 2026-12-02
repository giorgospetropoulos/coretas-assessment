import type { CampaignFilters, Currency } from '../../api/types'

export interface DashboardFiltersProps {
  value: CampaignFilters // what the user chose; empty fields = backend defaults
  onChange: (next: CampaignFilters) => void
  // What the backend actually used (its defaults included), shown when nothing is chosen.
  shown?: { start: string; end: string; currency: Currency }
}
