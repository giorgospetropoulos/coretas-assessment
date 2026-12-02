import { Alert, Button, Card, Flex, Tag, Tooltip, Typography } from 'antd'
import { useState } from 'react'

import type { CampaignFilters } from '../api/types'
import { useCampaigns, useInsights } from '../hooks/useDashboard'
import CampaignTable from './CampaignTable'
import DashboardFilters from './DashboardFilters'
import InsightsPanel from './InsightsPanel'

/** Filters, insights and the campaign table. Empty filters = the backend's defaults. */
export default function Dashboard() {
  const [filters, setFilters] = useState<CampaignFilters>({})
  const campaigns = useCampaigns(filters)
  const insights = useInsights(filters)
  const report = campaigns.data

  return (
    <Flex vertical gap="middle">
      <DashboardFilters
        value={filters}
        onChange={setFilters}
        shown={report && { start: report.start, end: report.end, currency: report.currency }}
      />

      {campaigns.isError && (
        <Alert
          type="error"
          showIcon
          title="Could not load campaigns"
          description={campaigns.error.message}
          action={<Button onClick={() => campaigns.refetch()}>Retry</Button>}
        />
      )}

      <InsightsPanel insights={insights.data?.insights ?? []} loading={insights.isPending} />

      <Card
        title="Campaigns"
        extra={
          report && (
            <Flex gap="small" align="center">
              <Typography.Text type="secondary">
                {report.campaigns.length} campaigns · {report.start} → {report.end} ·{' '}
                {report.currency}
              </Typography.Text>
              {report.fx_source === 'fallback' && (
                <Tooltip title="Live ECB rates could not be loaded; a fixed rate is used">
                  <Tag color="warning">fixed FX rate</Tag>
                </Tooltip>
              )}
            </Flex>
          )
        }
      >
        <CampaignTable
          report={report}
          insights={insights.data?.insights ?? []}
          loading={campaigns.isFetching}
        />
      </Card>
    </Flex>
  )
}
