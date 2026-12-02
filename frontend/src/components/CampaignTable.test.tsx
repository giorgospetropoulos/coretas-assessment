import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { campaign, insight, report } from '../test/fixtures'
import CampaignTable from './CampaignTable'

const shoes = campaign({ campaign_id: 'g1', campaign_name: 'PMax | Shoes', spend: 300 })
const bags = campaign({
  platform: 'meta',
  campaign_id: 'm1',
  campaign_name: 'Sales | Bags',
  campaign_type: 'sales',
  spend: 1439.65,
  conversion_value: 790.12,
})
const newsletter = campaign({
  platform: 'meta',
  campaign_id: 'm2',
  campaign_name: 'Leads | Newsletter',
  campaign_type: 'leads',
  spend: 50,
  conversions: 14,
  conversion_value: null,
})
const REPORT = report([shoes, bags, newsletter])

/** The clickable header cell (antd also renders hidden copies of titles for its tooltips). */
function header(container: HTMLElement, title: string): HTMLElement {
  return within(container.querySelector('thead') as HTMLElement).getByText(title)
}

function rowNames(container: HTMLElement): string[] {
  return [...container.querySelectorAll('tbody tr[data-row-key]')].map(
    (row) => row.querySelectorAll('td')[1].textContent ?? '',
  )
}

describe('CampaignTable', () => {
  it('shows money, or conversions when there is no value', () => {
    render(<CampaignTable report={REPORT} insights={[]} loading={false} />)

    expect(screen.getByText('€1,439.65')).toBeInTheDocument()
    expect(screen.getByText('€790.12')).toBeInTheDocument()
    expect(screen.getByText('14 conversions')).toBeInTheDocument()
  })

  it("shows the backend's totals for the campaigns shown", () => {
    const totals = { ...REPORT.totals, spend: 1789.65, conversion_value: 1290.12 }
    render(<CampaignTable report={{ ...REPORT, totals }} insights={[]} loading={false} />)

    expect(screen.getByText('Total (3 campaigns)')).toBeInTheDocument()
    expect(screen.getByText('€1,789.65')).toBeInTheDocument()
    expect(screen.getByText('€1,290.12')).toBeInTheDocument()
  })

  it('sorts by spend when the column header is clicked', async () => {
    const user = userEvent.setup()
    const { container } = render(<CampaignTable report={REPORT} insights={[]} loading={false} />)

    await user.click(header(container, 'Spend'))
    expect(rowNames(container)).toEqual(['Leads | Newsletter', 'PMax | Shoes', 'Sales | Bags'])

    await user.click(header(container, 'Spend'))
    expect(rowNames(container)).toEqual(['Sales | Bags', 'PMax | Shoes', 'Leads | Newsletter'])
  })

  it('keeps campaigns without a value last when sorting by value', async () => {
    const user = userEvent.setup()
    const { container } = render(<CampaignTable report={REPORT} insights={[]} loading={false} />)

    await user.click(header(container, 'Conversion Value'))
    expect(rowNames(container).at(-1)).toBe('Leads | Newsletter')

    await user.click(header(container, 'Conversion Value'))
    expect(rowNames(container).at(-1)).toBe('Leads | Newsletter')
  })

  it('marks campaigns that have insights', () => {
    render(
      <CampaignTable
        report={REPORT}
        insights={[insight({ platform: 'meta', campaign_id: 'm1', issue: 'Low return on Meta' })]}
        loading={false}
      />,
    )

    expect(screen.getByLabelText('Insights: Low return on Meta')).toBeInTheDocument()
    expect(screen.getAllByLabelText(/^Insights:/)).toHaveLength(1)
  })
})
