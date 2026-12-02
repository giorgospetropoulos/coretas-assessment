import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import App from './App'

describe('App shell', () => {
  it('shows the title and the create button', () => {
    render(<App />)

    expect(screen.getByRole('heading', { name: 'Coretas' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create campaigns/i })).toBeInTheDocument()
  })
})
