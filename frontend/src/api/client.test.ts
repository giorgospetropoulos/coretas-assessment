import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, withQuery } from './client'
import { createCampaigns, createPlan, getCampaigns } from './endpoints'
import type { MediaPlan } from './types'

function mockFetch(status: number, body: unknown) {
  const fetchMock = vi.fn(async () =>
    typeof body === 'string'
      ? new Response(body, { status })
      : new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

async function apiErrorFrom(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise
  } catch (error) {
    expect(error).toBeInstanceOf(ApiError)
    return error as ApiError
  }
  throw new Error('expected the request to fail')
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('withQuery', () => {
  it('leaves out empty values so the backend applies its defaults', () => {
    expect(
      withQuery('/api/campaigns', { start: '2026-11-23', end: undefined, currency: 'EUR', x: null }),
    ).toBe('/api/campaigns?start=2026-11-23&currency=EUR')
    expect(withQuery('/api/campaigns', {})).toBe('/api/campaigns')
  })
})

describe('endpoints', () => {
  it('GETs campaigns with the filters as query parameters', async () => {
    const fetchMock = mockFetch(200, { campaigns: [] })

    const report = await getCampaigns({ start: '2026-11-23', end: '2026-11-29', platform: 'meta' })

    expect(report).toEqual({ campaigns: [] })
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/campaigns?start=2026-11-23&end=2026-11-29&platform=meta',
      expect.objectContaining({ method: 'GET' }),
    )
  })

  it('POSTs the plan request as JSON', async () => {
    const fetchMock = mockFetch(200, { plan: {}, source: 'rules' })
    const body = { objective: 'sales' as const, daily_budget: 100, product_categories: ['bags'] }

    await createPlan(body)

    expect(fetchMock).toHaveBeenCalledWith('/api/plans', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  })

  it('passes the simulated failure as a query parameter', async () => {
    const fetchMock = mockFetch(201, {})

    await createCampaigns({} as MediaPlan, 'meta')

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/campaigns?simulate_failure=meta',
      expect.objectContaining({ method: 'POST' }),
    )
  })
})

describe('errors', () => {
  it('keeps the backend plan errors per field', async () => {
    mockFetch(422, {
      detail: [{ field: 'country', message: "Unsupported country 'XX'" }],
    })

    const error = await apiErrorFrom(createPlan({} as never))

    expect(error.status).toBe(422)
    expect(error.errors).toEqual([{ field: 'country', message: "Unsupported country 'XX'" }])
    expect(error.message).toBe("country: Unsupported country 'XX'")
  })

  it('treats a whole-plan error as not about one field', async () => {
    mockFetch(422, { detail: [{ field: 'plan', message: 'budget_split must add up' }] })

    const error = await apiErrorFrom(createCampaigns({} as MediaPlan))

    expect(error.errors).toEqual([{ field: '', message: 'budget_split must add up' }])
  })

  it("normalizes FastAPI's own validation errors to the same shape", async () => {
    mockFetch(422, {
      detail: [
        { loc: ['body', 'daily_budget'], msg: 'Input should be greater than 0', type: 'x' },
        { loc: ['query', 'currency'], msg: "Input should be 'EUR' or 'USD'", type: 'x' },
      ],
    })

    const error = await apiErrorFrom(getCampaigns())

    expect(error.errors).toEqual([
      { field: 'daily_budget', message: 'Input should be greater than 0' },
      { field: 'currency', message: "Input should be 'EUR' or 'USD'" },
    ])
  })

  it('keeps a plain message', async () => {
    mockFetch(422, { detail: 'start (2026-11-29) must be on or before end (2026-11-23)' })

    const error = await apiErrorFrom(getCampaigns())

    expect(error.errors).toEqual([
      { field: '', message: 'start (2026-11-29) must be on or before end (2026-11-23)' },
    ])
  })

  it('reports a response without JSON by its status', async () => {
    mockFetch(500, 'Internal Server Error')

    const error = await apiErrorFrom(getCampaigns())

    expect(error.status).toBe(500)
    expect(error.message).toBe('Request failed (500)')
  })

  it('reports an unreachable server', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('fetch failed')
      }),
    )

    const error = await apiErrorFrom(getCampaigns())

    expect(error.status).toBe(0)
    expect(error.message).toBe('Cannot reach the server')
  })
})
