import { render, screen } from '@testing-library/react'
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
const ok = (b: unknown) => Promise.resolve(new Response(JSON.stringify(b), { status: 200 }))

describe('CaseOptions', () => {
  it('shows each hospital with its live range, and free-flow only when traffic is unknown', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok(DATA)))
    render(<CaseOptions token="C-LIVE01" />)
    expect(await screen.findByText('4–7 min')).toBeInTheDocument()
    expect(screen.getByText('1 min free-flow (traffic unknown)')).toBeInTheDocument()
    expect(screen.queryByText(/(\d+)–\1 min/)).toBeNull()
    expect(screen.getByText(/Unconfirmed: CT scan, Stroke clot-busting/)).toBeInTheDocument()
    expect(fetch).toHaveBeenCalledWith('/api/cases/C-LIVE01/routes', expect.anything())
  })

  it('explains when the pickup location is unknown instead of guessing', async () => {
    vi.stubGlobal('fetch', vi.fn(() => ok({ case_token: 'C-X', condition: 'stemi', error: 'pickup_unknown' })))
    render(<CaseOptions token="C-X" />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/Pickup location is unknown/)
  })

  it('names the flooded spot a route avoids (test input, not live rain)', async () => {
    const flooded: CaseRoutes = { ...DATA,
      confirmed: [cand({ hospital_id: 'a', name: 'P D Hinduja Hospital & Medical Research Centre',
        route: { free_flow_min: 5, range_min: [5, 8], distance_km: 4.2, error: null, flood_avoided: ['Hindmata'] } })],
      flood: { active: [{ spot_id: 'hindmata', name: 'Hindmata', mm_per_h: 31 }], block_radius_m: 150, threshold_mm_per_h: 25, rain_error: null } }
    vi.stubGlobal('fetch', vi.fn(() => ok(flooded)))
    render(<CaseOptions token="C-LIVE01" />)
    expect(await screen.findByText('Avoids flooded Hindmata')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(/≥ 25 mm\/h at Hindmata.*150 m/)
  })
})
