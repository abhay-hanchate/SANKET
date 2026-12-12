import { render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { HospitalPanel } from '@/components/HospitalPanel'
import { MapLegend } from '@/components/MapLegend'
import { addHospitalLayer, HOSPITAL_LAYERS, HOSPITAL_SOURCE } from '@/components/hospitalLayer'
import type { HospitalCollection, HospitalDetail } from '@/lib/hospitals'
import type { Map as MlMap } from 'maplibre-gl'

// Shapes copied from the real /api/hospitals/{id} response for Nanavati (S2.2 check, 2026-12-12)
const KNOWN: HospitalDetail = {
  id: 'h:osm:node/3951526714', name: 'Nanavati Max Super Speciality Hospital', lat: 19.095968, lon: 72.840012,
  location_from: 'https://www.openstreetmap.org/node/3951526714', names_seen: ['Nanavati Hospital, Mumbai'],
  sources: [{ source: 'osm', url: 'https://www.openstreetmap.org/node/3951526714', name: 'Nanavati Hospital, Mumbai',
    address: 'S V Road , Vile Parle', facility_type: null, phone: null, website: 'https://www.nanavatihospital.org/' }],
  capabilities: [{ capability: 'emergency_24x7', source_url: 'https://www.nanavatimaxhospital.org/our-specialities/accident-and-emergency',
    evidence_quote: 'The Accident & Emergency operates around the clock', checked_on: '2026-12-12', note: null,
    machine_check: 'not_reachable', machine_checked_at: '2026-12-12T13:20:36+00:00' }],
}
const UNKNOWN: HospitalDetail = { ...KNOWN, id: 'h:osm:way/996699755', name: 'Thane Ultrasound Centre', capabilities: [] }

const ok = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }))
afterEach(() => vi.unstubAllGlobals())

describe('HospitalPanel', () => {
  it('shows each capability with its quote and source link', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok(KNOWN)))
    render(<HospitalPanel id={KNOWN.id} onClose={() => {}} />)
    expect(await screen.findByText(KNOWN.name)).toBeInTheDocument()
    expect(screen.getByText('24×7 emergency')).toBeInTheDocument()
    expect(screen.getByText(/operates around the clock/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /accident-and-emergency/ })).toHaveAttribute('href', KNOWN.capabilities[0].source_url)
    expect(screen.getByText('Page could not be reached by the script')).toBeInTheDocument()
    expect(screen.getByText(/not listed here are unknown/)).toBeInTheDocument()
    // missing phone is shown as unknown, never blank
    expect(screen.getByText('unknown')).toBeInTheDocument()
    expect(fetch).toHaveBeenCalledWith('/api/hospitals/h:osm:node/3951526714', expect.anything())
  })

  it('says capabilities are unknown when no source confirms any', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok(UNKNOWN)))
    render(<HospitalPanel id={UNKNOWN.id} onClose={() => {}} />)
    expect(await screen.findByText(/Capabilities unknown/)).toBeInTheDocument()
  })

  it('shows an error when the backend cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new Error('offline'))))
    vi.spyOn(console, 'error').mockImplementation(() => {})
    render(<HospitalPanel id={KNOWN.id} onClose={() => {}} />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/Is the backend running/)
  })
})

describe('MapLegend', () => {
  it('uses colour, icon and words, with counts', () => {
    render(<MapLegend counts={{ known: 23, unknown: 1547 }} />)
    const key = screen.getByRole('region', { name: 'Map key' })
    expect(within(key).getByText(/capabilities confirmed \(23\)/)).toBeInTheDocument()
    expect(within(key).getByText(/capabilities unknown \(1547\)/)).toBeInTheDocument()
  })
})

describe('addHospitalLayer', () => {
  it('adds source and layers, selects the nearest hospital on tap, and cleans up', () => {
    const handlers: Record<string, (e: unknown) => void> = {}
    const layers = new Set<string>()
    const map = {
      style: {},
      addSource: vi.fn(), removeSource: vi.fn(), getSource: vi.fn(() => ({})),
      addLayer: vi.fn((l: { id: string }) => layers.add(l.id)), removeLayer: vi.fn(), getLayer: vi.fn((id: string) => layers.has(id)),
      on: vi.fn((ev: string, _l: string, h: (e: unknown) => void) => { handlers[ev] = h }), off: vi.fn(),
      getCanvas: () => ({ style: {} as CSSStyleDeclaration }),
      project: ([x, y]: [number, number]) => ({ x: x * 100, y: y * 100 }),
    } as unknown as MlMap
    const data = { type: 'FeatureCollection', features: [], provenance: { built_at: null, loaded_at: null, sources: [], inputs: [] } } as HospitalCollection
    const onSelect = vi.fn()
    const cleanup = addHospitalLayer(map, data, onSelect)
    expect(map.addSource).toHaveBeenCalledWith(HOSPITAL_SOURCE, { type: 'geojson', data })
    expect([...layers]).toEqual(Object.values(HOSPITAL_LAYERS))
    handlers.click({ point: { x: 100, y: 100 }, features: [
      { geometry: { type: 'Point', coordinates: [1.2, 1] }, properties: { id: 'far', n_caps: 3 } },
      { geometry: { type: 'Point', coordinates: [1.01, 1] }, properties: { id: 'near', n_caps: 0 } },
    ] })
    expect(onSelect).toHaveBeenCalledWith('near')
    cleanup()
    expect(map.removeLayer).toHaveBeenCalledTimes(4)
    expect(map.removeSource).toHaveBeenCalledWith(HOSPITAL_SOURCE)
  })
})

