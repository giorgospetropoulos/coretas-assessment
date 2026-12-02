import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import App from './App'
import { renderWithProviders } from './test/render'

// The shell test doesn't need data: API calls never resolve.
vi.mock('./api/endpoints', () => ({
  getCampaigns: () => new Promise(() => {}),
  getInsights: () => new Promise(() => {}),
}))

describe('App shell', () => {
  it('shows the title, the create button and the dashboard', () => {
    renderWithProviders(<App />)

    expect(screen.getByRole('heading', { name: 'Coretas' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create campaigns/i })).toBeInTheDocument()
    expect(screen.getByText('Campaigns')).toBeInTheDocument()
  })
})
