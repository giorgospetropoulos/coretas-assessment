import { WarningFilled } from '@ant-design/icons'
import { Space, Table, Tag, Tooltip, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { SortOrder } from 'antd/es/table/interface'

import type { Campaign, CampaignStatus, Insight } from '../api/types'
import { formatConversions, formatMoney, formatNumber, formatPercent } from '../lib/format'
import type { CampaignTableProps, ConversionValueProps } from './types'

const PLATFORM_LABELS = { google: 'Google', meta: 'Meta' } as const
const STATUS_COLORS: Record<CampaignStatus, string> = {
  active: 'green',
  paused: 'default',
  created: 'blue',
  failed: 'red',
}

const keyOf = (c: Pick<Campaign, 'platform' | 'campaign_id'>) => `${c.platform}:${c.campaign_id}`
const byText = (pick: (c: Campaign) => string) => (a: Campaign, b: Campaign) =>
  pick(a).localeCompare(pick(b))
const byNumber = (pick: (c: Campaign) => number) => (a: Campaign, b: Campaign) =>
  pick(a) - pick(b)

/** Campaigns with a value first (by value); campaigns without one last, in either order. */
function byConversionValue(a: Campaign, b: Campaign, order?: SortOrder) {
  if (a.conversion_value === null && b.conversion_value === null) {
    return a.conversions - b.conversions
  }
  // antd reverses the result for descending order, so flip these to keep them last.
  const last = order === 'descend' ? -1 : 1
  if (a.conversion_value === null) return last
  if (b.conversion_value === null) return -last
  return a.conversion_value - b.conversion_value
}

function ConversionValue({ campaign }: ConversionValueProps) {
  if (campaign.conversion_value !== null) {
    return <>{formatMoney(campaign.conversion_value, campaign.currency)}</>
  }
  return (
    <Typography.Text type="secondary">
      {formatConversions(campaign.conversions)} conversions
    </Typography.Text>
  )
}

function columns(insightsByCampaign: Map<string, Insight[]>): ColumnsType<Campaign> {
  return [
    {
      title: 'Platform',
      dataIndex: 'platform',
      render: (platform: Campaign['platform']) => PLATFORM_LABELS[platform],
      sorter: byText((c) => c.platform),
    },
    {
      title: 'Campaign Name',
      dataIndex: 'campaign_name',
      sorter: byText((c) => c.campaign_name),
      render: (name: string, campaign) => {
        const insights = insightsByCampaign.get(keyOf(campaign))
        return (
          <Space size="small">
            {insights && (
              <Tooltip title={insights.map((i) => i.issue).join(' · ')}>
                <WarningFilled
                  aria-label={`Insights: ${insights.map((i) => i.issue).join(', ')}`}
                  style={{ color: '#faad14' }}
                />
              </Tooltip>
            )}
            {name}
          </Space>
        )
      },
    },
    {
      title: 'Campaign Type',
      dataIndex: 'campaign_type',
      render: (type: string) => <Tag>{type}</Tag>,
      sorter: byText((c) => c.campaign_type),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      render: (status: CampaignStatus) => <Tag color={STATUS_COLORS[status]}>{status}</Tag>,
      sorter: byText((c) => c.status),
    },
    {
      title: 'Spend',
      dataIndex: 'spend',
      align: 'right',
      render: (spend: number, c) => formatMoney(spend, c.currency),
      sorter: byNumber((c) => c.spend),
    },
    {
      title: 'Impressions',
      dataIndex: 'impressions',
      align: 'right',
      render: formatNumber,
      sorter: byNumber((c) => c.impressions),
    },
    {
      title: 'Clicks',
      dataIndex: 'clicks',
      align: 'right',
      render: formatNumber,
      sorter: byNumber((c) => c.clicks),
    },
    {
      title: 'CTR',
      dataIndex: 'ctr',
      align: 'right',
      render: formatPercent,
      sorter: byNumber((c) => c.ctr),
    },
    {
      title: 'Conversion Value',
      key: 'conversion_value',
      align: 'right',
      render: (_, campaign) => <ConversionValue campaign={campaign} />,
      sorter: byConversionValue,
    },
  ]
}

/** Every campaign in the range, sortable on any column, with the backend's totals row. */
export default function CampaignTable({ report, insights, loading }: CampaignTableProps) {
  const insightsByCampaign = new Map<string, Insight[]>()
  for (const insight of insights) {
    const key = keyOf(insight)
    insightsByCampaign.set(key, [...(insightsByCampaign.get(key) ?? []), insight])
  }

  const totals = report?.totals
  return (
    <Table<Campaign>
      rowKey={keyOf}
      columns={columns(insightsByCampaign)}
      dataSource={report?.campaigns ?? []}
      loading={loading}
      pagination={false}
      size="middle"
      scroll={{ x: 'max-content' }}
      summary={() =>
        totals && (
          <Table.Summary.Row className="totals-row">
            <Table.Summary.Cell index={0} colSpan={4}>
              <strong>Total ({report.campaigns.length} campaigns)</strong>
            </Table.Summary.Cell>
            <Table.Summary.Cell index={4} align="right">
              <strong>{formatMoney(totals.spend, totals.currency)}</strong>
            </Table.Summary.Cell>
            <Table.Summary.Cell index={5} align="right">
              <strong>{formatNumber(totals.impressions)}</strong>
            </Table.Summary.Cell>
            <Table.Summary.Cell index={6} align="right">
              <strong>{formatNumber(totals.clicks)}</strong>
            </Table.Summary.Cell>
            <Table.Summary.Cell index={7} align="right">
              <strong>{formatPercent(totals.ctr)}</strong>
            </Table.Summary.Cell>
            <Table.Summary.Cell index={8} align="right">
              <Tooltip title="Sum of reported conversion values. Conversions of campaigns without a value aren't included.">
                <strong>{formatMoney(totals.conversion_value, totals.currency)}</strong>
              </Tooltip>
            </Table.Summary.Cell>
          </Table.Summary.Row>
        )
      }
    />
  )
}
