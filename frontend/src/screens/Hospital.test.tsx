import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DataSourcesProvider } from '@/components/DataSources'
import Hospital from '@/screens/Hospital'

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear() })

// Test input: a hold as the backend returns it (crew-entered values; deadline 60 s ahead of the test clock).
const deadline = () => new Date(Date.now() + 60_000).toISOString()
const hold = () => ({
  hospital_id: 'osm:way/1', requests: [{ case_token: 'C-7F3K2Q', hospital_id: 'osm:way/1', state: 'hold_pending', deadline: deadline(),
    reason: null, updated_at: '2026-12-13T10:00:00+00:00', card: { case_token: 'C-7F3K2Q', condition: 'stroke', age_band: '60_plus', sex: 'female', vitals: { heart_rate: 96 } } }],
  hold_timeout_s: 90, decline_reasons: [],
})
const ok = (b: unknown) => Promise.resolve(new Response(JSON.stringify(b), { status: 200 }))
const renderAt = (url: string) => render(<MemoryRouter initialEntries={[url]}><DataSourcesProvider><Hospital /></DataSourcesProvider></MemoryRouter>)

describe('Hospital screen', () => {
  it('shows the hold card with countdown, unknown for missing vitals, and no name', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok(hold())))
    renderAt('/hospital?id=osm:way/1&name=Test')
    expect(await screen.findByText('Stroke')).toBeInTheDocument()
    expect(screen.getByText('60+')).toBeInTheDocument()
    expect(screen.getByText('96')).toBeInTheDocument()
    expect(screen.getAllByText('unknown').length).toBeGreaterThan(0)
    expect(screen.getByRole('timer')).toHaveTextContent(/(59|60) s left/)
  })

  it('declines with a reason through the handshake endpoint', async () => {
    const f = vi.fn((url: string, _init?: RequestInit) => url.includes('/handshake')
      ? ok({ case_token: 'C-7F3K2Q', hospital_id: 'osm:way/1', state: 'declined', deadline: null, reason: 'no_bed', updated_at: null })
      : ok(hold()))
    vi.stubGlobal('fetch', f)
    renderAt('/hospital?id=osm:way/1')
    await userEvent.click(await screen.findByRole('button', { name: 'Decline' }))
    await userEvent.click(screen.getByRole('button', { name: 'No bed' }))
    expect(await screen.findByText('Declined C-7F3K2Q.')).toBeInTheDocument()
    const call = f.mock.calls.find((c) => c[0].includes('/handshake'))
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({ hospital_id: 'osm:way/1', event: 'declined', reason: 'no_bed' })
  })

  it('asks which hospital when none is set', () => {
    vi.stubGlobal('fetch', vi.fn(() => ok({ type: 'FeatureCollection', features: [] })))
    renderAt('/hospital')
    expect(screen.getByText('Which hospital is this screen for?')).toBeInTheDocument()
  })

  it('shows an accepted case with its ETA basis and the team-ready checklist', async () => {
    const inbox = { ...hold(), requests: [], team_ready_min: 10, heartbeat_s: 60,
      incoming: [{ case_token: 'C-7F3K2Q', condition: 'stroke', age_band: null, sex: null,
        eta: { range_min: [3, 5], free_flow_min: 3.4, error: null, basis: 'pickup_to_hospital', at: '2026-12-13T10:00:00+00:00' },
        team_ready: { checklist: ['stroke_code', 'ct_on_hold'], eta_fast_min: 3, at: '2026-12-13T10:00:00+00:00' } }] }
    vi.stubGlobal('fetch', vi.fn(() => ok(inbox)))
    renderAt('/hospital?id=osm:way/1')
    expect(await screen.findByText('Arrives in 3–5 min')).toBeInTheDocument()
    expect(screen.getByText(/from the pickup point/)).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent(/Get the team ready.*Call stroke code.*Hold the CT scanner/)
  })

  it('shows when an ambulance in a tunnel is expected back in signal', async () => {
    const inbox = { ...hold(), requests: [], team_ready_min: 10, heartbeat_s: 60,
      incoming: [{ case_token: 'C-7F3K2Q', condition: 'stemi', age_band: null, sex: null, eta: null, team_ready: null,
        dead_zone: { name: 'Mumbai Coastal Road', length_m: 2900, expected_back_at: '2026-12-13T09:03:40Z', at: '2026-12-13T09:00:00Z' } }] }
    vi.stubGlobal('fetch', vi.fn(() => ok(inbox)))
    renderAt('/hospital?id=osm:way/1')
    const note = await screen.findByText(/In a tunnel \(Mumbai Coastal Road\): no updates expected until about/)
    expect(note.textContent).toMatch(/2026.*\(estimate\)$/)
  })
})
