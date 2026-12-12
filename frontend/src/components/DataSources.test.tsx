import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import i18n from '@/i18n'
import { DataSourcesButton, DataSourcesProvider } from '@/components/DataSources'
import { useScreenSources } from '@/lib/data-sources-context'
import type { ScreenSource } from '@/lib/provenance'

// Test fixtures only (never shipped): real source names/URLs, no data values.
const SOURCES: ScreenSource[] = [
  { id: 'osm', name: 'OpenStreetMap', kind: 'real', url: 'https://www.openstreetmap.org', fetched_at: '2026-12-12T10:00:00+05:30', licence: 'ODbL', usedForKey: 'dataSources.title' },
  { id: 'hospital_screen', name: 'Hospital screen', kind: 'live', usedForKey: 'dataSources.title' },
]

function Screen({ sources }: { sources: ScreenSource[] }) {
  useScreenSources(sources)
  return null
}

function setup(sources: ScreenSource[]) {
  render(
    <DataSourcesProvider>
      <DataSourcesButton />
      <Screen sources={sources} />
    </DataSourcesProvider>,
  )
}

beforeEach(async () => {
  await i18n.changeLanguage('en')
})

test('empty screen shows the rule and the empty message', async () => {
  setup([])
  await userEvent.click(screen.getByRole('button', { name: /data sources/i }))
  const dialog = screen.getByRole('dialog', { name: 'Data sources' })
  expect(within(dialog).getByText(/Nothing is invented/)).toBeInTheDocument()
  expect(within(dialog).getByText('This screen shows no data yet.')).toBeInTheDocument()
})

test('lists sources with kind word, link, licence, and unknown fetch time', async () => {
  setup(SOURCES)
  await userEvent.click(screen.getByRole('button', { name: /data sources/i }))
  const dialog = screen.getByRole('dialog')
  const items = within(dialog).getAllByRole('listitem')
  expect(items).toHaveLength(2)
  expect(within(items[0]).getByText('OpenStreetMap')).toBeInTheDocument()
  expect(within(items[0]).getByText('Real data')).toBeInTheDocument()
  expect(within(items[0]).getByText('ODbL')).toBeInTheDocument()
  const link = within(items[0]).getByRole('link', { name: /open source/i })
  expect(link).toHaveAttribute('href', 'https://www.openstreetmap.org')
  expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  expect(within(items[1]).getByText('Live input')).toBeInTheDocument()
  // fetch time and licence both missing: each shows "unknown", never a blank
  expect(within(items[1]).getAllByText('unknown')).toHaveLength(2)
  expect(within(items[1]).queryByRole('link')).toBeNull()
})

test('panel is translated (Marathi) and closes with a labelled button', async () => {
  await i18n.changeLanguage('mr')
  setup(SOURCES)
  await userEvent.click(screen.getByRole('button', { name: /डेटा स्रोत/ }))
  const dialog = screen.getByRole('dialog')
  expect(within(dialog).getByText('खरी माहिती')).toBeInTheDocument()
  await userEvent.click(within(dialog).getByRole('button', { name: 'बंद करा' }))
  expect(screen.queryByRole('dialog')).toBeNull()
})
