import { PlusOutlined } from '@ant-design/icons'
import { Button, Layout, Typography } from 'antd'
import { useState } from 'react'

import Dashboard from './components/Dashboard'
import CreateCampaignsModal from './components/create/CreateCampaignsModal'

const { Header, Content } = Layout

export default function App() {
  const [creating, setCreating] = useState(false)

  return (
    <Layout className="app">
      <Header className="app-header">
        <Typography.Title level={3} className="app-title">
          Coretas
        </Typography.Title>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreating(true)}>
          Create Campaigns
        </Button>
      </Header>
      <Content className="app-content">
        <Dashboard />
      </Content>
      <CreateCampaignsModal open={creating} onClose={() => setCreating(false)} />
    </Layout>
  )
}
