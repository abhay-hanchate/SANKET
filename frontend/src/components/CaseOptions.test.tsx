import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { CaseOptions } from '@/components/CaseOptions'
import type { CaseRoutes, RoutedCandidate } from '@/lib/cases'

afterEach(() => vi.unstubAllGlobals())

// Values from the live S3.3 run on 2026-12-12 (stroke, pickup at Hindmata): GraphHopper + TomTom.
const cand = (over: Partial<RoutedCandidate>): RoutedCandidate => ({
  hospital_id: 'h', name: 'x', gate: 'confirmed', required: ['ct_scan', 'stroke_thrombolysis'], confirmed: [], missing: [],
  straight_line_m: 0, within_limit: true, route: { free_flow_min: 3.7, range_min: [4, 7], distance_km: 3.71, error: null }, ...over,
})
const DATA: CaseRoutes = {
  case_token: 'C-LIVE01', condition: 'stroke', time_limit_min: 60,
  confirmed: [cand({ hospital_id: 'a', name: 'P D Hinduja Hospital & Medical Research Centre' })],
  unconfirmed: [cand({ hospital_id: 'b', name: 'Tata Memorial Cancer Hospital', gate: 'unconfirmed', missing: ['ct_scan', 'stroke_thrombolysis'],
    route: { free_flow_min: 0.8, range_min: null, distance_km: 0.85, error: null } })],
  over_limit: [],
}
// ranked/top as the backend builds them from the same two hospitals
const R1 = { ...DATA.confirmed![0], tier: 2 as const, rank: 1,
  reason: { tier: 2, stabilise_first: false, confirmed: ['ct_scan', 'stroke_thrombolysis'], missing: [], range_min: [4, 7] as [number, number], fastest_in_tier: true, flood_avoided: [] } }
const R2 = { ...DATA.unconfirmed![0], tier: 3 as const, rank: 2,
  reason: { tier: 3, stabilise_first: false, confirmed: [], missing: ['ct_scan', 'stroke_thrombolysis'], range_min: null, fastest_in_tier: true, flood_avoided: [] } }
DATA.ranked = [R1, R2]
DATA.top = [R1, R2]
DATA.bypass = null
const ok = (b: unknown) => Promise.resolve(new Response(JSON.stringify(b), { status: 200 }))

describe('CaseOptions', () => {
  it('shows each hospital with its live range, and free-flow only when traffic is unknown', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok(DATA)))
    render(<CaseOptions token="C-LIVE01" />)
    expect(await screen.findByText('4–7 min')).toBeInTheDocument()
    expect(screen.getByText('1 min free-flow (traffic unknown)')).toBeInTheDocument()
    expect(screen.queryByText(/(\d+)–\1 min/)).toBeNull()
    expect(screen.getByText(/Capability not confirmed: CT scan, Stroke clot-busting/)).toBeInTheDocument()
    expect(fetch).toHaveBeenCalledWith('/api/cases/C-LIVE01/routes', expect.anything())
  })

  it('explains when the pickup location is unknown instead of guessing', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok({ case_token: 'C-X', condition: 'stemi', error: 'pickup_unknown' })))
    render(<CaseOptions token="C-X" />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/Pickup location is unknown/)
  })

  it('names the flooded spot a route avoids (test input, not live rain)', async () => {
    const fl = cand({ hospital_id: 'a', name: 'P D Hinduja Hospital & Medical Research Centre',
        route: { free_flow_min: 5, range_min: [5, 8], distance_km: 4.2, error: null, flood_avoided: ['Hindmata'] } })
    const flooded: CaseRoutes = { ...DATA, ranked: [fl], top: [fl],
      flood: { active: [{ spot_id: 'hindmata', name: 'Hindmata', mm_per_h: 31 }], block_radius_m: 150, threshold_mm_per_h: 25, rain_error: null } }
    vi.stubGlobal('fetch', vi.fn(() => ok(flooded)))
    render(<CaseOptions token="C-LIVE01" />)
    expect(await screen.findByText('Avoids flooded Hindmata')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(/≥ 25 mm\/h at Hindmata.*150 m/)
  })

  it('shows top cards with tier + reason, the bypass text, and records a one-tap override', async () => {
    const withBypass: CaseRoutes = { ...DATA, bypass: { recommended_id: 'a', nearest_id: 'b', nearest_name: 'Tata Memorial Cancer Hospital',
      nearest_gate: 'unconfirmed', extra_min: 5, within_threshold: true,
      threshold: { minutes: 43, source: "D'Anna et al., JAHA 2026", url: 'https://doi.org/10.1161/JAHA.125.044364', note: '' } } }
    const f = vi.fn((url: string, _init?: RequestInit) => url.endsWith('/destination')
      ? ok({ case_token: 'C-LIVE01', destination_hospital_id: 'b', override: true, chosen_at: '2026-12-13T00:00:00+00:00' })
      : ok(withBypass))
    vi.stubGlobal('fetch', f)
    render(<CaseOptions token="C-LIVE01" />)
    expect(await screen.findByText('T2 Capable')).toBeInTheDocument()
    expect(screen.getByText(/Capability confirmed: CT scan, Stroke clot-busting \(thrombolysis\); readiness unknown · fastest in its tier/)).toBeInTheDocument()
    expect(screen.getByText(/is 5 min closer, but its capability is unconfirmed/)).toBeInTheDocument()
    expect(screen.getByText(/43 min .*This gap is within it/)).toBeInTheDocument()
    fireEvent.click(screen.getAllByRole('button', { name: 'Send here' })[1])
    expect(await screen.findByText(/Destination set: Tata Memorial Cancer Hospital \(your choice/)).toBeInTheDocument()
    expect(JSON.parse(String(f.mock.calls[1]?.[1]?.body))).toEqual({ hospital_id: 'b', recommended_id: 'a', standby_id: 'a' })
  })
})
