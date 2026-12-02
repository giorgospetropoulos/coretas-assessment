import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../api/client'
import { createCampaigns, createPlan } from '../../api/endpoints'
import type { CreationResponse, MediaPlan, PlatformResult } from '../../api/types'
import { renderWithProviders } from '../../test/render'
import CreateCampaignsModal from './CreateCampaignsModal'

vi.mock('../../api/endpoints', () => ({
  createPlan: vi.fn(),
  createCampaigns: vi.fn(),
  getCampaigns: vi.fn(),
  getInsights: vi.fn(),
}))

const PLAN: MediaPlan = {
  objective: 'sales',
  daily_budget: 100,
  geo: ['GR'],
  product_categories: ['running shoes'],
  budget_split: { google: 60, meta: 40 },
  creative: {
    headlines: ['Shop Running Shoes', 'Running Shoes Deals', 'New Running Shoes In Stock'],
    descriptions: [
      'Discover running shoes at great prices. Order online today.',
      'Quality running shoes for every need. Browse the full range online.',
    ],
    primary_text: 'Find the best running shoes. Shop the collection online today.',
  },
  keywords: ['running shoes', 'buy running shoes'],
}

function platformResult(overrides: Partial<PlatformResult> = {}): PlatformResult {
  return {
    status: 'created',
    campaign_id: 'google-caaa8a5172',
    campaign_name: 'Coretas | Sales | Running Shoes | GR',
    request_body: { customerId: '1234567890' },
    error: null,
    ...overrides,
  }
}

async function fillInputsAndGenerate(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('Daily budget (EUR)'), '100')
  await user.type(screen.getByLabelText('Product categories'), 'running shoes{enter}')
  await user.click(screen.getByRole('button', { name: 'Generate plan' }))
}

beforeEach(() => {
  vi.mocked(createPlan).mockReset()
  vi.mocked(createCampaigns).mockReset()
})

describe('CreateCampaignsModal', () => {
  it('generates a plan, shows it for editing, creates both campaigns and refreshes', async () => {
    const user = userEvent.setup()
    vi.mocked(createPlan).mockResolvedValue({ plan: PLAN, source: 'rules' })
    const result: CreationResponse = {
      google: platformResult(),
      meta: platformResult({ campaign_id: 'meta-031cc3306f', request_body: { ad_account_id: 'act_1' } }),
    }
    vi.mocked(createCampaigns).mockResolvedValue(result)
    const { queryClient } = renderWithProviders(<CreateCampaignsModal open onClose={vi.fn()} />)
    const invalidate = vi.spyOn(queryClient, 'invalidateQueries')

    await fillInputsAndGenerate(user)

    expect(createPlan).toHaveBeenCalledWith({
      objective: 'sales',
      daily_budget: 100,
      product_categories: ['running shoes'],
      country: 'GR',
      google_share: 60,
    })
    // Preview: editable fields with character counters
    expect(await screen.findByLabelText('Headline 1')).toHaveValue('Shop Running Shoes')
    expect(screen.getByText('18 / 30')).toBeInTheDocument()

    await user.clear(screen.getByLabelText('Headline 1'))
    await user.type(screen.getByLabelText('Headline 1'), 'Edited Headline')
    await user.click(screen.getByRole('button', { name: 'Create All' }))

    const sentPlan = vi.mocked(createCampaigns).mock.calls[0][0]
    expect(sentPlan).toEqual({
      ...PLAN,
      creative: { ...PLAN.creative, headlines: ['Edited Headline', ...PLAN.creative.headlines.slice(1)] },
    })
    expect(vi.mocked(createCampaigns).mock.calls[0][1]).toBeUndefined() // server setting
    expect(await screen.findByText('Both campaigns were created')).toBeInTheDocument()
    expect(screen.getByText('meta-031cc3306f')).toBeInTheDocument()
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ['campaigns'] })
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ['insights'] })
  })

  it('shows an API error under the field it is about', async () => {
    const user = userEvent.setup()
    vi.mocked(createPlan).mockRejectedValue(
      new ApiError(422, [{ field: 'country', message: "Unsupported country 'XX'" }]),
    )
    renderWithProviders(<CreateCampaignsModal open onClose={vi.fn()} />)

    await fillInputsAndGenerate(user)

    expect(await screen.findByText("Unsupported country 'XX'")).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Generate plan' })).toBeInTheDocument() // still step 1
  })

  it('can simulate a Meta failure and shows it next to the created Google campaign', async () => {
    const user = userEvent.setup()
    vi.mocked(createPlan).mockResolvedValue({ plan: PLAN, source: 'rules' })
    vi.mocked(createCampaigns).mockResolvedValue({
      google: platformResult(),
      meta: platformResult({
        status: 'failed',
        campaign_id: 'failed-meta-419d2d8bff',
        error: 'Simulated Meta failure',
      }),
    })
    renderWithProviders(<CreateCampaignsModal open onClose={vi.fn()} />)

    await fillInputsAndGenerate(user)
    await user.click(await screen.findByRole('radio', { name: 'Meta' }))
    await user.click(screen.getByRole('button', { name: 'Create All' }))

    expect(vi.mocked(createCampaigns).mock.calls[0][1]).toBe('meta')
    expect(await screen.findByText('Google Ads was created; Meta Ads failed')).toBeInTheDocument()
    expect(screen.getByText('Simulated Meta failure')).toBeInTheDocument()
  })
})
