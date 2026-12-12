import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DataSourcesProvider } from '@/components/DataSources'
import Driver from '@/screens/Driver'

vi.mock('@/components/MumbaiMap', () => ({ MumbaiMap: () => <div data-testid="map" /> }))
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear() })

// Shape and values from the live /drive response for a stroke case at Hindmata (2026-12-13).
const VIEW = { case_token: 'C-GVX5EW', condition: 'stroke',
  destination: { id: 'h:osm:way/113716576', name: 'P D Hinduja Hospital & Medical Research Centre (Mahim)', lat: 19.033, lon: 72.838 },
  origin: { lat: 19.009618, lon: 72.842035, basis: 'pickup' },
  route: { range_min: [3, 4], free_flow_min: 3.7, distance_km: 3.71, error: null, coordinates: [[72.842, 19.0096], [72.838, 19.033]] },
  hold: { state: 'accepted', chip: 'confirmed', deadline: null } }
const ok = (b: unknown) => Promise.resolve(new Response(JSON.stringify(b), { status: 200 }))
const renderAt = (url: string) => render(<MemoryRouter initialEntries={[url]}><DataSourcesProvider><Driver /></DataSourcesProvider></MemoryRouter>)

describe('Driver screen', () => {
  it('shows one big "Go to X, a–b min" line and the status chip', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok(VIEW)))
    renderAt('/driver?case=C-GVX5EW')
    expect(await screen.findByText('Go to P D Hinduja Hospital & Medical Research Centre (Mahim), 3–4 min')).toBeInTheDocument()
    expect(screen.getByText('Hospital confirmed')).toBeInTheDocument()
    expect(screen.getByText(/from the pickup point/)).toBeInTheDocument()
  })

  it('asks for the case token when none is set', () => {
    renderAt('/driver')
    expect(screen.getByLabelText('Case token')).toBeInTheDocument()
  })
})
