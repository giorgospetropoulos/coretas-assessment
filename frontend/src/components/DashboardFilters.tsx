import { DatePicker, Flex, Select } from 'antd'
import dayjs, { type Dayjs } from 'dayjs'

import type { CampaignType, Currency, Platform } from '../api/types'
import type { DashboardFiltersProps } from './types'

const DATE_FORMAT = 'YYYY-MM-DD'

const CURRENCIES: { value: Currency; label: string }[] = [
  { value: 'EUR', label: 'EUR (€)' },
  { value: 'USD', label: 'USD ($)' },
]
const PLATFORMS: { value: Platform; label: string }[] = [
  { value: 'google', label: 'Google' },
  { value: 'meta', label: 'Meta' },
]
const CAMPAIGN_TYPES: { value: CampaignType; label: string }[] = [
  { value: 'pmax', label: 'Performance Max' },
  { value: 'search', label: 'Search' },
  { value: 'sales', label: 'Sales' },
  { value: 'leads', label: 'Leads' },
]

/** Date range, currency, platform and type. Everything is sent to the backend. */
export default function DashboardFilters({ value, onChange, shown }: DashboardFiltersProps) {
  const start = value.start ?? shown?.start
  const end = value.end ?? shown?.end

  function changeRange(dates: [Dayjs | null, Dayjs | null] | null) {
    // Clearing the picker goes back to the backend's default range.
    onChange({
      ...value,
      start: dates?.[0]?.format(DATE_FORMAT),
      end: dates?.[1]?.format(DATE_FORMAT),
    })
  }

  return (
    <Flex gap="small" wrap align="center">
      <DatePicker.RangePicker
        aria-label="Date range"
        value={start && end ? [dayjs(start), dayjs(end)] : null}
        onChange={changeRange}
        allowClear
      />
      <Select
        aria-label="Currency"
        style={{ width: 120 }}
        options={CURRENCIES}
        value={value.currency ?? shown?.currency}
        onChange={(currency: Currency) => onChange({ ...value, currency })}
      />
      <Select
        aria-label="Platform"
        style={{ width: 150 }}
        placeholder="All platforms"
        allowClear
        options={PLATFORMS}
        value={value.platform}
        onChange={(platform?: Platform) => onChange({ ...value, platform })}
      />
      <Select
        aria-label="Campaign type"
        style={{ width: 180 }}
        placeholder="All campaign types"
        allowClear
        options={CAMPAIGN_TYPES}
        value={value.campaign_type}
        onChange={(campaign_type?: CampaignType) => onChange({ ...value, campaign_type })}
      />
    </Flex>
  )
}
