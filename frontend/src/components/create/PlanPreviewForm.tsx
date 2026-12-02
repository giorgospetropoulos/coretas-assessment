import { MinusCircleOutlined, PlusOutlined } from '@ant-design/icons'
import {
  Alert,
  Button,
  Divider,
  Flex,
  Form,
  Input,
  InputNumber,
  Radio,
  Select,
  Slider,
  Typography,
} from 'antd'
import { useState } from 'react'

import { ApiError } from '../../api/client'
import type { MediaPlan } from '../../api/types'
import { useCreateCampaigns } from '../../hooks/useCreateCampaigns'
import { googleShareOf, splitBudget } from '../../lib/budget'
import { COUNTRIES } from '../../lib/countries'
import { toFormErrors } from '../../lib/formErrors'
import { formatMoney } from '../../lib/format'
import type { FieldPath, PlanPreviewFormProps, PlanPreviewValues } from '../types'

const HEADLINE_MAX = 30
const DESCRIPTION_MAX = 90
const MIN_HEADLINES = 3
const MAX_HEADLINES = 5
const LIST_FIELDS = ['geo', 'product_categories', 'keywords']

function toValues(plan: MediaPlan): PlanPreviewValues {
  return {
    objective: plan.objective,
    daily_budget: plan.daily_budget,
    google_share: googleShareOf(plan.budget_split),
    geo: plan.geo,
    product_categories: plan.product_categories,
    creative: { ...plan.creative },
    keywords: plan.keywords,
    simulate_failure: '',
  }
}

function toPlan(values: PlanPreviewValues): MediaPlan {
  return {
    objective: values.objective,
    daily_budget: values.daily_budget,
    geo: values.geo,
    product_categories: values.product_categories,
    budget_split: splitBudget(values.daily_budget, values.google_share),
    creative: values.creative,
    keywords: values.keywords,
  }
}

/** API field -> this form's field. The split is edited through the Google share. */
function previewField(path: FieldPath): FieldPath | null {
  const [first] = path
  if (first === 'budget_split') return ['google_share']
  if (LIST_FIELDS.includes(String(first))) return [first]
  if (first === 'creative' || first === 'objective' || first === 'daily_budget') return path
  return null
}

/** Step 2: the generated plan, every field editable, then "Create All". */
export default function PlanPreviewForm({ plan, onBack, onCreated }: PlanPreviewFormProps) {
  const [form] = Form.useForm<PlanPreviewValues>()
  const create = useCreateCampaigns()
  const [generalErrors, setGeneralErrors] = useState<string[]>([])
  const budget = Form.useWatch('daily_budget', form)
  const share = Form.useWatch('google_share', form)
  const split = budget && share ? splitBudget(budget, share) : plan.budget_split

  async function submit(values: PlanPreviewValues) {
    setGeneralErrors([])
    try {
      const result = await create.mutateAsync({
        plan: toPlan(values),
        simulateFailure: values.simulate_failure || undefined,
      })
      onCreated(result)
    } catch (error) {
      const errors = error instanceof ApiError ? error.errors : [{ field: '', message: String(error) }]
      const { fields, general } = toFormErrors(errors, previewField)
      // Paths come from the API at runtime, so they cannot match the typed field names.
      form.setFields(fields as Parameters<typeof form.setFields>[0])
      setGeneralErrors(general)
    }
  }

  return (
    <Form<PlanPreviewValues>
      form={form}
      layout="vertical"
      initialValues={toValues(plan)}
      onFinish={submit}
      requiredMark={false}
    >
      {generalErrors.length > 0 && (
        <Alert type="error" showIcon title={generalErrors.join('; ')} style={{ marginBottom: 16 }} />
      )}

      <Flex gap="middle" wrap>
        <Form.Item label="Objective" name="objective">
          <Radio.Group
            optionType="button"
            options={[
              { label: 'Sales', value: 'sales' },
              { label: 'Leads', value: 'leads' },
            ]}
          />
        </Form.Item>
        <Form.Item label="Daily budget (EUR)" name="daily_budget" rules={[{ required: true }]}>
          <InputNumber min={0.01} precision={2} step={10} prefix="€" style={{ width: 160 }} />
        </Form.Item>
        <Form.Item label="Countries" name="geo" style={{ minWidth: 220 }}>
          <Select mode="multiple" options={COUNTRIES} />
        </Form.Item>
      </Flex>
      <Form.Item
        label="Budget split"
        name="google_share"
        extra={`Google ${formatMoney(split.google, 'EUR')} · Meta ${formatMoney(split.meta, 'EUR')} per day`}
      >
        <Slider min={1} max={99} tooltip={{ formatter: (v) => `Google ${v}%` }} />
      </Form.Item>
      <Form.Item label="Product categories" name="product_categories">
        <Select mode="tags" open={false} tokenSeparators={[',']} />
      </Form.Item>

      <Divider titlePlacement="start" plain>
        Creative
      </Divider>
      <Form.List name={['creative', 'headlines']}>
        {(fields, { add, remove }) => (
          <Form.Item label={`Headlines (${MIN_HEADLINES}–${MAX_HEADLINES})`} required>
            <Flex vertical gap={8}>
              {fields.map((field, index) => (
                <Flex key={field.key} gap="small" align="start">
                  <Form.Item
                    name={field.name}
                    rules={[{ required: true, whitespace: true, message: 'Enter a headline' }]}
                    style={{ flex: 1, marginBottom: 0 }}
                  >
                    <Input showCount maxLength={HEADLINE_MAX} aria-label={`Headline ${index + 1}`} />
                  </Form.Item>
                  <Button
                    icon={<MinusCircleOutlined />}
                    aria-label={`Remove headline ${index + 1}`}
                    disabled={fields.length <= MIN_HEADLINES}
                    onClick={() => remove(field.name)}
                  />
                </Flex>
              ))}
              <Button
                icon={<PlusOutlined />}
                disabled={fields.length >= MAX_HEADLINES}
                onClick={() => add('')}
                style={{ alignSelf: 'start' }}
              >
                Add headline
              </Button>
            </Flex>
          </Form.Item>
        )}
      </Form.List>
      <Form.List name={['creative', 'descriptions']}>
        {(fields) => (
          <Form.Item label="Descriptions (2)" required>
            <Flex vertical gap={8}>
              {fields.map((field, index) => (
                <Form.Item
                  key={field.key}
                  name={field.name}
                  rules={[{ required: true, whitespace: true, message: 'Enter a description' }]}
                  style={{ marginBottom: 0 }}
                >
                  <Input.TextArea
                    showCount
                    maxLength={DESCRIPTION_MAX}
                    autoSize
                    aria-label={`Description ${index + 1}`}
                  />
                </Form.Item>
              ))}
            </Flex>
          </Form.Item>
        )}
      </Form.List>
      <Form.Item
        label="Primary text (Meta)"
        name={['creative', 'primary_text']}
        rules={[{ required: true, whitespace: true, message: 'Enter the primary text' }]}
      >
        <Input.TextArea autoSize />
      </Form.Item>
      <Form.Item
        label="Keywords (Google search themes)"
        name="keywords"
        rules={[{ required: true, type: 'array', min: 1, message: 'Add at least one keyword' }]}
      >
        <Select mode="tags" open={false} tokenSeparators={[',']} />
      </Form.Item>

      <Divider titlePlacement="start" plain>
        Demo
      </Divider>
      <Form.Item
        label="Simulate a failure"
        name="simulate_failure"
        extra="For demonstrating that one platform failing doesn't block the other."
      >
        <Radio.Group
          options={[
            { label: 'Off (server setting)', value: '' },
            { label: 'Google', value: 'google' },
            { label: 'Meta', value: 'meta' },
            { label: 'Both', value: 'both' },
          ]}
        />
      </Form.Item>

      <Flex justify="space-between">
        <Button onClick={onBack} disabled={create.isPending}>
          Back
        </Button>
        <Flex gap="small" align="center">
          <Typography.Text type="secondary">Campaigns are created paused.</Typography.Text>
          <Button type="primary" htmlType="submit" loading={create.isPending}>
            Create All
          </Button>
        </Flex>
      </Flex>
    </Form>
  )
}
