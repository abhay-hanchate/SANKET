import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DataSourcesProvider } from '@/components/DataSources'
import i18n from '@/i18n'
import Driver from '@/screens/Driver'

vi.mock('@/components/MumbaiMap', () => ({ MumbaiMap: () => <div data-testid="map" /> }))
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); Object.defineProperty(navigator, 'geolocation', { value: undefined, configurable: true }) })

function geolocation(cb: (ok: PositionCallback, fail: PositionErrorCallback) => void) {
  Object.defineProperty(navigator, 'geolocation', { configurable: true, value: { watchPosition: (ok: PositionCallback, fail: PositionErrorCallback) => { cb(ok, fail); return 1 }, clearWatch: () => {} } })
}

// Shape and values from the live /drive response for a stroke case at Hindmata (2026-12-13).
const VIEW = { case_token: 'C-GVX5EW', condition: 'stroke',
  destination: { id: 'h:osm:way/113716576', name: 'P D Hinduja Hospital & Medical Research Centre (Mahim)', lat: 19.033, lon: 72.838 },
  origin: { lat: 19.009618, lon: 72.842035, basis: 'pickup' },
  route: { range_min: [3, 4], free_flow_min: 3.7, distance_km: 3.71, error: null, coordinates: [[72.842, 19.0096], [72.838, 19.033]] },
  hold: { state: 'accepted', chip: 'confirmed', deadline: null } }
// Device-position view: a shortened part of the live Hindmata -> Hinduja route (2026-12-13).
const DEV = { ...VIEW, origin: { lat: 19.0101, lon: 72.842, basis: 'device' },
  route: { ...VIEW.route, coordinates: [[72.842, 19.0096], [72.842, 19.0106], [72.842, 19.0116], [72.843, 19.0116]],
    instructions: [{ sign: 0, street_name: 'Vincent Road', distance_m: 222, interval: [0, 2], exit_number: null },
      { sign: 2, street_name: 'Lady Jamshedji Road', distance_m: 105, interval: [2, 3], exit_number: null },
      { sign: 4, street_name: null, distance_m: 0, interval: [3, 3], exit_number: null }] } }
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

  it('shows "unknown" when location permission is denied and keeps the pickup-based route', async () => {
    geolocation((_ok, fail) => fail({ code: 1, PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3, message: '' } as GeolocationPositionError))
    const f = vi.fn(() => ok(VIEW)); vi.stubGlobal('fetch', f)
    renderAt('/driver?case=C-GVX5EW')
    expect(await screen.findByText('Your location: unknown (permission denied)')).toBeInTheDocument()
    expect(f).toHaveBeenCalledWith('/api/cases/C-GVX5EW/drive', expect.anything())
  })

  it('sends the live position to /drive and shows the next turn', async () => {
    geolocation((ok) => ok({ coords: { latitude: 19.0101, longitude: 72.842, accuracy: 12 }, timestamp: 0 } as GeolocationPosition))
    const f = vi.fn(() => ok(DEV)); vi.stubGlobal('fetch', f)
    renderAt('/driver?case=C-GVX5EW')
    expect(await screen.findByText('Turn right onto Lady Jamshedji Road')).toBeInTheDocument()
    expect(screen.getByText('In 170 m:')).toBeInTheDocument()
    expect(screen.getByText('Your location: live (±12 m)')).toBeInTheDocument()
    expect(f).toHaveBeenCalledWith('/api/cases/C-GVX5EW/drive?lat=19.0101&lon=72.842&acc=12', expect.anything())
  })

  it('speaks the next turn in words when voice is switched on, and says when the language has no voice', async () => {
    geolocation((ok) => ok({ coords: { latitude: 19.0101, longitude: 72.842, accuracy: 12 }, timestamp: 0 } as GeolocationPosition))
    const spoken: { text: string; lang: string }[] = []
    vi.stubGlobal('SpeechSynthesisUtterance', class { text: string; voice: unknown; lang = ''; constructor(t: string) { this.text = t } })
    vi.stubGlobal('speechSynthesis', { getVoices: () => [{ lang: 'en-IN', name: 'Heera' }], addEventListener: () => {}, removeEventListener: () => {},
      cancel: () => {}, speak: (u: { text: string; lang: string }) => spoken.push({ text: u.text, lang: u.lang }) })
    vi.stubGlobal('fetch', vi.fn(() => ok(DEV)))
    renderAt('/driver?case=C-GVX5EW')
    await userEvent.click(await screen.findByRole('button', { name: 'Voice off' }))
    await waitFor(() => expect(spoken.map((s) => s.text)).toContain('In 170 metres, Turn right onto Lady Jamshedji Road'))
    expect(spoken.map((s) => s.text).slice(0, 3)).toEqual(['Voice prompts on', 'Go to P D Hinduja Hospital & Medical Research Centre (Mahim)', 'In 170 metres, Turn right onto Lady Jamshedji Road'])
    expect(spoken[0].lang).toBe('en-IN')
    await i18n.changeLanguage('mr')
    expect(await screen.findByText('या उपकरणावर मराठी आवाज नाही: लिहिलेल्या सूचना पाहा, किंवा भाषा बदला.')).toBeInTheDocument()
    await i18n.changeLanguage('en')
  })

  it('warns before a tunnel, with its dated signal report, and tells the hospital once', async () => {
    geolocation((ok) => ok({ coords: { latitude: 18.9440, longitude: 72.8235, accuracy: 10 }, timestamp: 0 } as GeolocationPosition))
    // test input: a straight line north in ~111 m steps; tunnel on points 6..9; OSM record as served by /api/tunnels
    const line: [number, number][] = Array.from({ length: 12 }, (_, i) => [72.8235, 18.944 + i * 0.001])
    const view = { ...DEV, route: { range_min: [6, 8], free_flow_min: 2.2, distance_km: 1.22, error: null, coordinates: line, instructions: [],
      tunnels: [{ from: 6, to: 9, length_m: 334, time_s: 25, source: 'GraphHopper road_environment=tunnel (OSM tunnel tag)',
        osm: { id: 't:way/1078682564', name: 'Mumbai Coastal Road', length_m: 3243,
          signal: { current: 'unknown', reports: [{ finding: 'no_signal_reported', reported_on: '2024-04-04', source_url: 'https://indianexpress.com/' }] } } }] } }
    const f = vi.fn((url: string) => ok(url.includes('dead-zone') ? {} : view)); vi.stubGlobal('fetch', f)
    renderAt('/driver?case=C-GVX5EW')
    expect(await screen.findByText('Tunnel in 670 m:')).toBeInTheDocument()
    expect(screen.getByText(/No mobile signal was reported inside \(2024-04-04/)).toBeInTheDocument()
    expect(await screen.findByText('Hospital told to expect no updates.')).toBeInTheDocument()
    const posts = f.mock.calls.filter(([u]) => String(u).includes('dead-zone'))
    expect(posts).toHaveLength(1)
    expect(JSON.parse((posts[0] as unknown as [string, RequestInit])[1].body as string)).toEqual(
      { tunnel_id: 't:way/1078682564', name: 'Mumbai Coastal Road', length_m: 334, entry_in_s: 72, time_in_s: 25 })
  })

  it('shows the re-route to the standby until the new hospital confirms', async () => {
    const sw = { from: { id: 'h:osm:way/113716576', name: 'P D Hinduja Hospital & Medical Research Centre (Mahim)' },
      to: { id: 'h:osm:way/1', name: 'Bombay Hospital' }, why: 'timeout', reason: null, at: '2026-12-13T09:00:00+00:00' }
    vi.stubGlobal('fetch', vi.fn(() => ok({ ...VIEW, destination: { ...VIEW.destination, id: 'h:osm:way/1', name: 'Bombay Hospital' },
      hold: { state: 'hold_pending', chip: 'waiting', deadline: null }, switch: sw })))
    renderAt('/driver?case=C-GVX5EW')
    expect(await screen.findByText(/Re-routed: .* did not answer in 90 s\. Now go to Bombay Hospital\./)).toBeInTheDocument()
  })

  it('does not mark a Hindi headline as English (screen readers use the page language)', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok(VIEW)))
    await i18n.changeLanguage('hi')
    renderAt('/driver?case=C-GVX5EW')
    const h = await screen.findByText(/P D Hinduja Hospital & Medical Research Centre \(Mahim\) जाएँ/)
    expect(h.closest('[lang="en"]')).toBeNull()
    await i18n.changeLanguage('en')
  })

  it('asks for the case token when none is set', () => {
    renderAt('/driver')
    expect(screen.getByLabelText('Case token')).toBeInTheDocument()
  })
})
