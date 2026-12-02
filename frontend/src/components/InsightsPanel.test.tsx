import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { insight } from '../test/fixtures'
import InsightsPanel from './InsightsPanel'

describe('InsightsPanel', () => {
  it('lists each insight with its suggestion and reason', () => {
    const insights = [
      insight(),
      insight({
        rule: 'low_value',
        campaign_id: 'm2',
        campaign_name: 'Sales | Kids Sportswear',
        issue: 'Low return on Meta',
        suggestion: "Reduce the budget of 'Sales | Kids Sportswear' or pause it",
        reason: 'Returns 1.23 EUR per EUR vs Meta average 3.41',
      }),
    ]

    render(<InsightsPanel insights={insights} loading={false} />)

    expect(screen.getByText('Insights (2)')).toBeInTheDocument()
    expect(
      screen.getByText('Low CTR on Meta · Sales | Fitness Apparel | Broad'),
    ).toBeInTheDocument()
    expect(
      screen.getByText("Reduce the budget of 'Sales | Kids Sportswear' or pause it"),
    ).toBeInTheDocument()
    expect(screen.getByText('Returns 1.23 EUR per EUR vs Meta average 3.41')).toBeInTheDocument()
  })

  it('says so when there are no issues', () => {
    render(<InsightsPanel insights={[]} loading={false} />)

    expect(screen.getByText('Insights (0)')).toBeInTheDocument()
    expect(screen.getByText('No issues found for this period.')).toBeInTheDocument()
  })
})
