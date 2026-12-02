import { Alert, Button, Flex, Form, InputNumber, Radio, Select, Slider, Typography } from 'antd'
import { useState } from 'react'

import { ApiError } from '../../api/client'
import type { BudgetSplit, Objective } from '../../api/types'
import { useGeneratePlan } from '../../hooks/useCreateCampaigns'
import { DEFAULT_GOOGLE_SHARE, splitBudget } from '../../lib/budget'
import { COUNTRIES, DEFAULT_COUNTRY } from '../../lib/countries'
import { toFormErrors } from '../../lib/formErrors'
import { formatMoney } from '../../lib/format'
import type { FieldPath, PlanInputFormProps, PlanInputValues } from '../types'

const DEFAULTS: Partial<PlanInputValues> = {
  objective: 'sales',
  product_categories: [],
  country: DEFAULT_COUNTRY,
  google_share: DEFAULT_GOOGLE_SHARE.sales,
}

/** API field -> this form's field (list fields like product_categories.0 map to the list). */
function inputField([first]: FieldPath): FieldPath | null {
  const fields = ['objective', 'daily_budget', 'product_categories', 'country', 'google_share']
  return fields.includes(String(first)) ? [first] : null
}

/** Step 1: objective, daily budget, categories, country and the Google/Meta split. */
export default function PlanInputForm({ initialValues, onGenerated }: PlanInputFormProps) {
  const [form] = Form.useForm<PlanInputValues>()
  const generate = useGeneratePlan()
  const [generalErrors, setGeneralErrors] = useState<string[]>([])
  const budget = Form.useWatch('daily_budget', form)
  const share = Form.useWatch('google_share', form)
  const split = budget && share ? splitBudget(budget, share) : undefined

  async function submit(values: PlanInputValues) {
    setGeneralErrors([])
    try {
      const { plan } = await generate.mutateAsync(values)
      onGenerated(plan, values)
    } catch (error) {
      const errors = error instanceof ApiError ? error.errors : [{ field: '', message: String(error) }]
      const { fields, general } = toFormErrors(errors, inputField)
      // Paths come from the API at runtime, so they cannot match the typed field names.
      form.setFields(fields as Parameters<typeof form.setFields>[0])
      setGeneralErrors(general)
    }
  }

  function changeObjective(changed: Partial<PlanInputValues>) {
    // Follow the objective's default split until the user moves the slider themselves.
    if (changed.objective && !form.isFieldTouched('google_share')) {
      form.setFieldValue('google_share', DEFAULT_GOOGLE_SHARE[changed.objective as Objective])
    }
  }

  return (
    <Form<PlanInputValues>
      form={form}
      layout="vertical"
      initialValues={initialValues ?? DEFAULTS}
      onFinish={submit}
      onValuesChange={changeObjective}
      requiredMark={false}
    >
      {generalErrors.length > 0 && (
        <Alert type="error" showIcon title={generalErrors.join('; ')} style={{ marginBottom: 16 }} />
      )}
      <Form.Item label="Objective" name="objective">
        <Radio.Group
          optionType="button"
          options={[
            { label: 'Sales', value: 'sales' },
            { label: 'Leads', value: 'leads' },
          ]}
        />
      </Form.Item>
      <Form.Item
        label="Daily budget (EUR)"
        name="daily_budget"
        rules={[{ required: true, message: 'Enter a daily budget' }]}
      >
        <InputNumber min={0.01} precision={2} step={10} prefix="€" style={{ width: 200 }} />
      </Form.Item>
      <Form.Item
        label="Product categories"
        name="product_categories"
        rules={[{ required: true, type: 'array', min: 1, message: 'Add at least one category' }]}
        extra="Type a category and press Enter"
      >
        <Select mode="tags" open={false} placeholder="e.g. running shoes" tokenSeparators={[',']} />
      </Form.Item>
      <Form.Item label="Country" name="country">
        <Select options={COUNTRIES} style={{ width: 240 }} />
      </Form.Item>
      <Form.Item label="Budget split" name="google_share" extra={splitText(split)}>
        <Slider min={1} max={99} tooltip={{ formatter: (v) => `Google ${v}%` }} />
      </Form.Item>
      <Flex justify="end">
        <Button type="primary" htmlType="submit" loading={generate.isPending}>
          Generate plan
        </Button>
      </Flex>
    </Form>
  )
}

function splitText(split?: BudgetSplit) {
  return split ? (
    <Typography.Text>
      Google {formatMoney(split.google, 'EUR')} · Meta {formatMoney(split.meta, 'EUR')} per day
    </Typography.Text>
  ) : (
    'Google gets this share of the daily budget; Meta gets the rest'
  )
}
