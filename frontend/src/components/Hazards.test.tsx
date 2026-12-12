import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Map as MlMap, MapLayerMouseEvent } from 'maplibre-gl'
import { FloodSpotPanel, TunnelPanel } from '@/components/HazardPanels'
import { MapLegend } from '@/components/MapLegend'
import { addFloodLayer, FLOOD_SOURCE } from '@/components/hazardLayers'
import { ownsTap } from '@/components/mapPriority'
import type { FloodSpotRain, RainResponse, TunnelProps } from '@/lib/hazards'

// Shapes as returned by /api/flood-spots/rain (S1.9); quote and URL are the real Hindmata source.
const SPOT: FloodSpotRain = {
  spot_id: 'hindmata', name: 'Hindmata (Dadar East / Parel)', lat: 19.009618, lon: 72.842035,
  anchor: 'OSM bus stops "Hindmata Cinema"',
  sources: [{ role: 'flooding', url: 'https://www.mid-day.com/mumbai/mumbai-news/article/mumbai-heavy-rain-floods-hindmata-gandhi-market-andheri-subway-again-23594220',
    quote: 'the chronic waterlogging spots of Hindmata in Dadar East and Gandhi Market area near Matunga faced flooding', checked_on: '2026-12-12' }],
  previous_hour_mm: 26.4, previous_hour_ending: '2026-12-12T12:00:00+00:00', current_hour_mm: 3.1,
  current_hour_ending: '2026-12-12T13:00:00+00:00', mm_per_h: 26.4, level: 'flood_risk',
  grid_cell: { lat: 19.0158, lon: 72.8698, elevation_m: 12 },
}
const RAIN: RainResponse = {
  spots: [SPOT], thresholds_mm_per_h: { flood_risk: 25, severe: 50, sources: ['https://nidm.gov.in/journal/PDF/Journal/Journal20092/Journal20092b.pdf'] },
  cache_age_s: 10, stale: false, error: null,
  provenance: { id: 'open_meteo', name: 'Open-Meteo Forecast API', kind: 'live', url: 'https://open-meteo.com/en/docs', licence: 'CC BY 4.0', fetched_at: '2026-12-12T12:20:00+00:00' },
}

describe('FloodSpotPanel', () => {
  it('shows live mm/h, the level in words, the rule and the quoted source', () => {
    render(<FloodSpotPanel spot={SPOT} rain={RAIN} onClose={() => {}} />)
    expect(screen.getAllByText('26.4 mm/h').length).toBeGreaterThan(0)
    expect(screen.getByText('Flood risk')).toBeInTheDocument()
    expect(screen.getByText(/At 25 mm\/h or more/)).toBeInTheDocument()
    expect(screen.getByText(/chronic waterlogging spots of Hindmata/)).toBeInTheDocument()
    expect(screen.getByText(/no tide data/i)).toBeInTheDocument()
  })

  it('shows unknown, never a number, when rain is missing', () => {
    const none = { ...SPOT, previous_hour_mm: null, current_hour_mm: null, mm_per_h: null, level: 'unknown' as const, grid_cell: null }
    render(<FloodSpotPanel spot={none} rain={{ ...RAIN, spots: [none], error: 'offline', provenance: { ...RAIN.provenance, fetched_at: null } }} onClose={() => {}} />)
    expect(screen.getByText('Rain unknown')).toBeInTheDocument()
    expect(screen.getByText(/rain is unknown/)).toBeInTheDocument()
    expect(screen.queryByText(/mm\/h$/)).toBeNull()
  })
})

describe('TunnelPanel', () => {
  it('lists dated reports and keeps the current signal unknown', () => {
    const tunnel: TunnelProps = {
      id: 't:way/1078682564', name: 'Mumbai Coastal Road', length_m: 3243, n_reports: 1,
      osm_ways: [{ ref: 'way/1078682564', url: 'https://www.openstreetmap.org/way/1078682564', name: 'Mumbai Coastal Road' }],
      signal: { current: 'unknown', reports: [{ finding: 'no_signal_reported', reported_on: '2024-04-04',
        source_url: 'https://indianexpress.com/article/cities/mumbai/mumbai-coastal-road-first-accident-car-hitting-tunnel-wall-9251957/',
        quote: 'could not get mobile network inside the tunnel and the emergency communication system was not easily visible',
        checked_on: '2026-12-12', note: null }] },
    }
    render(<TunnelPanel tunnel={tunnel} onClose={() => {}} />)
    expect(screen.getByText('3243 m')).toBeInTheDocument()
    expect(screen.getByText('No mobile signal reported')).toBeInTheDocument()
    expect(screen.getByText(/could not get mobile network/)).toBeInTheDocument()
    expect(screen.getByText('unknown')).toBeInTheDocument()
  })
})

describe('MapLegend', () => {
  it('has a word for every rain level and the tunnel line', () => {
    render(<MapLegend counts={null} rainFetchedAt={null} />)
    for (const w of [/Low risk/, /Flood risk: 25/, /Severe: 50/, /Rain unknown/, /Tunnel/]) expect(screen.getByText(w)).toBeInTheDocument()
  })
})

describe('addFloodLayer', () => {
  it('puts the level and the translated label on each spot', () => {
    const map = { style: {}, addSource: vi.fn(), addLayer: vi.fn(), on: vi.fn(), off: vi.fn(), getLayer: vi.fn(() => undefined),
      getSource: vi.fn(), removeLayer: vi.fn(), removeSource: vi.fn() } as unknown as MlMap
    addFloodLayer(map, [SPOT], (s) => `${s.name} label`, () => {})
    const data = (map.addSource as ReturnType<typeof vi.fn>).mock.calls[0][1].data
    expect((map.addSource as ReturnType<typeof vi.fn>).mock.calls[0][0]).toBe(FLOOD_SOURCE)
    expect(data.features[0].properties).toEqual({ id: 'hindmata', name: SPOT.name, level: 'flood_risk', label: `${SPOT.name} label` })
  })
})

describe('ownsTap', () => {
  it('gives a tap to the flood spot over a hospital, and to a hospital over a tunnel', () => {
    const under = new Set(['flood-hit', 'hospitals-hit', 'tunnels-hit'])
    const map = { getLayer: () => ({}), queryRenderedFeatures: (_p: unknown, o: { layers: string[] }) => (under.has(o.layers[0]) ? [{}] : []) } as unknown as MlMap
    const e = { point: { x: 1, y: 1 } } as MapLayerMouseEvent
    expect(ownsTap(map, e, 'flood-hit')).toBe(true)
    expect(ownsTap(map, e, 'hospitals-hit')).toBe(false)
    under.delete('flood-hit')
    expect(ownsTap(map, e, 'hospitals-hit')).toBe(true)
    expect(ownsTap(map, e, 'tunnels-hit')).toBe(false)
  })
})

describe('layer switches', () => {
  it('turns the flood layer off and says routing still avoids flooded spots', async () => {
    const { default: userEvent } = await import('@testing-library/user-event')
    const onChange = vi.fn()
    const { rerender } = render(<MapLegend counts={null} visible={{ hospitals: true, flood: true, tunnels: true }} onVisibleChange={onChange} />)
    const sw = screen.getByRole('switch', { name: /Flood spots/ })
    expect(sw).toHaveAttribute('aria-checked', 'true')
    await userEvent.click(sw)
    expect(onChange).toHaveBeenCalledWith({ hospitals: true, flood: false, tunnels: true })
    rerender(<MapLegend counts={null} visible={{ hospitals: true, flood: false, tunnels: true }} onVisibleChange={onChange} />)
    expect(screen.getByRole('switch', { name: /Flood spots/ })).toHaveAttribute('aria-checked', 'false')
    expect(screen.getByRole('status')).toHaveTextContent(/Routing still avoids flooded spots/)
  })
})

describe('CasesPanel', () => {
  it('shows the empty state when the case log has no open cases', async () => {
    const { CasesPanel } = await import('@/components/CasesPanel')
    const { MemoryRouter } = await import('react-router')
    render(<MemoryRouter><CasesPanel cases={[]} failed={false} /></MemoryRouter>)
    expect(screen.getByRole('link', { name: /New case/ })).toHaveAttribute('href', '/dispatcher/new')
    expect(screen.getByRole('heading', { name: /Active cases/ })).toHaveTextContent('(0)')
    expect(screen.getByText('No active cases')).toBeInTheDocument()
  })

  it('lists a case by token with unknown fields shown as unknown', async () => {
    const { CasesPanel } = await import('@/components/CasesPanel')
    const { MemoryRouter } = await import('react-router')
    render(<MemoryRouter><CasesPanel failed={false} cases={[{ case_token: 'T2', created_at: '2026-12-12T11:00:00+00:00', updated_at: null, status: 'open',
      condition: null, age_band: null, sex: null, destination_hospital_id: null, destination_name: null, standby_hospital_id: null, standby_name: null }]} /></MemoryRouter>)
    expect(screen.getByText('T2')).toBeInTheDocument()
    expect(screen.getAllByText('unknown')).toHaveLength(2)
  })

  it('active case shows an automatic switch to the standby', async () => {
    const { CasesPanel } = await import('@/components/CasesPanel')
    const { MemoryRouter } = await import('react-router')
    render(<MemoryRouter><CasesPanel failed={false} cases={[{ case_token: 'T3', created_at: '2026-12-12T11:00:00+00:00', updated_at: null, status: 'open',
      condition: 'stroke', age_band: null, sex: null, destination_hospital_id: 'h:2', destination_name: 'Bombay Hospital', standby_hospital_id: null, standby_name: null,
      switch: { from: { id: 'h:1', name: 'Hinduja' }, to: { id: 'h:2', name: 'Bombay Hospital' }, why: 'declined', reason: 'on_diversion', at: '2026-12-12T11:05:00+00:00' } }]} /></MemoryRouter>)
    expect(screen.getByText(/Re-routed: Hinduja said no \(On diversion\)\. Now go to Bombay Hospital\./)).toBeInTheDocument()
  })
})
