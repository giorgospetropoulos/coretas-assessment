import { Alert, Button, Card, Collapse, Descriptions, Flex, Tag, Typography } from 'antd'

import type { Platform } from '../../api/types'
import type { CreationResultProps, PlatformResultCardProps } from '../types'

const PLATFORMS: Platform[] = ['google', 'meta']
const LABELS: Record<Platform, string> = { google: 'Google Ads', meta: 'Meta Ads' }

function PlatformResultCard({ platform, result }: PlatformResultCardProps) {
  const created = result.status === 'created'
  return (
    <Card
      title={LABELS[platform]}
      extra={<Tag color={created ? 'blue' : 'red'}>{result.status}</Tag>}
      style={{ flex: '1 1 320px', minWidth: 0 }}
    >
      <Descriptions
        column={1}
        size="small"
        items={[
          { key: 'id', label: 'Campaign ID', children: <Typography.Text code>{result.campaign_id}</Typography.Text> },
          { key: 'name', label: 'Name', children: result.campaign_name },
          ...(result.error
            ? [{ key: 'error', label: 'Error', children: <Typography.Text type="danger">{result.error}</Typography.Text> }]
            : []),
        ]}
      />
      {result.request_body && (
        <Collapse
          size="small"
          style={{ marginTop: 12 }}
          items={[
            {
              key: 'body',
              label: 'Request body',
              children: (
                <pre className="request-body">{JSON.stringify(result.request_body, null, 2)}</pre>
              ),
            },
          ]}
        />
      )}
    </Card>
  )
}

/** Step 3: what happened on each platform. */
export default function CreationResult({ result, onClose }: CreationResultProps) {
  const created = PLATFORMS.filter((p) => result[p].status === 'created')
  const failed = PLATFORMS.filter((p) => result[p].status === 'failed')
  const summary =
    failed.length === 0
      ? 'Both campaigns were created'
      : created.length === 0
        ? 'Both campaigns failed'
        : `${LABELS[created[0]]} was created; ${LABELS[failed[0]]} failed`

  return (
    <Flex vertical gap="middle">
      <Alert
        type={failed.length === 0 ? 'success' : created.length === 0 ? 'error' : 'warning'}
        showIcon
        title={summary}
        description="They now appear in the dashboard with their status and zero metrics."
      />
      <Flex gap="middle" wrap>
        {PLATFORMS.map((platform) => (
          <PlatformResultCard key={platform} platform={platform} result={result[platform]} />
        ))}
      </Flex>
      <Flex justify="end">
        <Button type="primary" onClick={onClose}>
          Close
        </Button>
      </Flex>
    </Flex>
  )
}
