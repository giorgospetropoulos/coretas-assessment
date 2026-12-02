import { Alert, Collapse, Flex, Skeleton, Typography } from 'antd'

import type { InsightsPanelProps } from './types'

/** Problems found in the shown period, each with a suggested action. Open by default. */
export default function InsightsPanel({ insights, loading }: InsightsPanelProps) {
  const body = loading ? (
    <Skeleton active paragraph={{ rows: 2 }} />
  ) : insights.length === 0 ? (
    <Typography.Text type="secondary">No issues found for this period.</Typography.Text>
  ) : (
    <Flex vertical gap="small">
      {insights.map((insight) => (
        <Alert
          key={`${insight.rule}:${insight.platform}:${insight.campaign_id}`}
          type="warning"
          showIcon
          title={`${insight.issue} · ${insight.campaign_name}`}
          description={
            <>
              <div>{insight.suggestion}</div>
              <Typography.Text type="secondary">{insight.reason}</Typography.Text>
            </>
          }
        />
      ))}
    </Flex>
  )

  return (
    <Collapse
      defaultActiveKey={['insights']}
      items={[
        {
          key: 'insights',
          label: loading ? 'Insights' : `Insights (${insights.length})`,
          children: body,
        },
      ]}
    />
  )
}
