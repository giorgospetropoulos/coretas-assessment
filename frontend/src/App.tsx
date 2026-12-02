import { PlusOutlined } from '@ant-design/icons'
import { Button, Layout, Typography } from 'antd'

import Dashboard from './components/Dashboard'

const { Header, Content } = Layout

export default function App() {
  return (
    <Layout className="app">
      <Header className="app-header">
        <Typography.Title level={3} className="app-title">
          Coretas
        </Typography.Title>
        <Button type="primary" icon={<PlusOutlined />}>
          Create Campaigns
        </Button>
      </Header>
      <Content className="app-content">
        <Dashboard />
      </Content>
    </Layout>
  )
}
