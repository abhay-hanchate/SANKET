import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DataSourcesProvider } from '@/components/DataSources'
import Trust, { type TrustData } from '@/screens/Trust'

afterEach(() => vi.unstubAllGlobals())
// Shape of GET /api/trust (S9.1); counts as returned for a live test DB on 2026-12-13.
const DATA: TrustData = {
  hospitals: [
    { hospital_id: 'osm:way/1', name: 'P D Hinduja Hospital', claims: 4, matched: 0, turned_away: 1, pending: 3, score: 0 },
    { hospital_id: 'osm:way/2', name: 'Bombay Hospital', claims: 1, matched: 0, turned_away: 0, pending: 1, score: null },
  ],
  overall: { claims: 5, matched: 0, turned_away: 1, score: 0 },
  tried: { cases: 14, two_plus: 4 },
}

describe('Trust dashboard', () => {
  it('shows every score beside its counts, unknown with no settled claim, and the 2+ counter', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify(DATA), { status: 200 }))))
    render(<MemoryRouter><DataSourcesProvider><Trust /></DataSourcesProvider></MemoryRouter>)
    const list = await screen.findByRole('list', { name: '2 hospitals' })
    expect(list).toHaveTextContent('P D Hinduja Hospital0% kept4 claims · 0 matched · 1 turned away · 3 pending')
    expect(list).toHaveTextContent('Bombay Hospitalunknown: no settled claim yet1 claims')
    expect(screen.getByRole('group', { name: 'Cases that had to try 2+ hospitals' })).toHaveTextContent('4 of 14 cases')
    expect(screen.getByRole('group', { name: 'All hospitals' })).toHaveTextContent('5 claims · 0 matched · 1 turned away')
    expect(screen.getByText(/Score = matched ÷/)).toBeInTheDocument()
  })
})
